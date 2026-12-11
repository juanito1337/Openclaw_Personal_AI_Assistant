from __future__ import annotations

import argparse
import os
import selectors
import subprocess
import sys
from collections.abc import Callable
from typing import Any

from personal_assistant.agent_tool_orchestration import MAX_CAPTURE_BYTES, MAX_ERROR_BYTES
from personal_assistant.mail_search import MailSearchFilters
from personal_assistant.nextcloud_access import AccessSnapshot
from personal_assistant.nextcloud_connection import admit_projection, load_access_snapshot


def run_mail_child(
    command: list[str], environment: dict[str, str], initial: AccessSnapshot | None, *, reads_nextcloud: bool
) -> int:
    if initial is None and reads_nextcloud:
        initial = load_access_snapshot()
    if initial is None or not initial.managed:
        return subprocess.run(command, check=False, env=environment).returncode

    # Drain both pipes while the worker runs, including excess bytes. A large
    # diagnostic must neither deadlock the worker nor publish a partial result.
    stdout, stderr = bytearray(), bytearray()
    exceeded = False
    with admit_projection(initial):
        process = subprocess.Popen(command, env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    with process, selectors.DefaultSelector() as selector:
        assert process.stdout is not None and process.stderr is not None
        for pipe, buffer, limit in (
            (process.stdout, stdout, MAX_CAPTURE_BYTES), (process.stderr, stderr, MAX_ERROR_BYTES)
        ):
            selector.register(pipe, selectors.EVENT_READ, (buffer, limit))
        while selector.get_map():
            for key, _ in selector.select():
                chunk = os.read(key.fd, 65536)
                if not chunk:
                    selector.unregister(key.fd)
                    continue
                buffer, limit = key.data
                remaining = limit - len(buffer)
                buffer.extend(chunk[:remaining])
                exceeded |= len(chunk) > remaining
    # The parent owns publication. This is the snapshot from invocation,
    # including the connection revision, even if a child loaded later state.
    with admit_projection(initial):
        if exceeded:
            print("output-limit", file=sys.stderr, flush=True)
            return 1
        for stream, data in ((sys.stdout, stdout), (sys.stderr, stderr)):
            stream.write(data.decode("utf-8", errors="replace"))
            stream.flush()
        return process.returncode


def run_external(args: argparse.Namespace, *, initial=None) -> int:
    command = [sys.executable, "-m", "mail_agent"]
    if args.mail_command in {"status", "doctor", "guide"}:
        command.append(args.mail_command)
    elif args.mail_command == "dry-run":
        if not 0 < args.shutdown_reserve < args.max_runtime:
            raise ValueError("--shutdown-reserve muss positiv und kleiner als --max-runtime sein")
        command += [
            "run", "--dry-run", "--no-digest", "--limit", str(max(1, args.limit)),
            "--max-runtime", str(args.max_runtime), "--shutdown-reserve", str(args.shutdown_reserve),
        ]
    elif args.mail_command == "run":
        command += ["run", "--no-digest", "--limit", str(max(1, args.limit))]
        if args.drain:
            command += [
                "--drain",
                "--batch-size",
                str(max(1, args.batch_size)),
                "--max-messages",
                str(max(1, args.max_messages)),
                "--max-runtime",
                str(max(1, args.max_runtime)),
                "--max-batches",
                str(max(1, args.max_batches)),
            ]
    elif args.mail_command == "orders-import":
        command += ["orders-import", "--limit", str(max(1, args.limit))]
        if args.dry_run:
            command.append("--dry-run")
    elif args.mail_command == "spam-review":
        command += ["spam-review", "--limit", str(max(1, args.limit))]
        if args.dry_run:
            command.append("--dry-run")
    elif args.mail_command == "review":
        command += ["review", args.review_command]
        if args.review_command == "status":
            command += ["--days", str(max(1, args.days))]
        elif args.review_command == "list":
            command += ["--reason", args.reason, "--limit", str(max(1, args.limit))]
        elif args.review_command == "suggest":
            command += [
                "--folder",
                args.folder,
                "--message-id",
                args.message_id,
                "--expected-subject",
                args.expected_subject,
            ]
    elif args.mail_command == "folders":
        command += ["folders", args.folders_command]
        if args.folders_command == "activate-relevant":
            command += ["--relevant", args.relevant]
        if args.folders_command in {"apply", "activate-relevant", "activate-invoices"} and args.yes:
            command.append("--yes")
    elif args.mail_command == "index":
        command += ["index", args.index_command]
        if args.index_command == "capabilities":
            if args.no_raw_probe:
                command.append("--no-raw-probe")
        elif args.index_command in {"backfill", "canary"}:
            if args.index_command == "canary":
                for folder in args.folder:
                    command += ["--folder", folder]
            command += [
                "--page-size",
                str(args.page_size),
                "--max-pages",
                str(args.max_pages),
                "--max-messages",
                str(args.max_messages),
                "--max-bytes",
                str(args.max_bytes),
                "--max-message-bytes",
                str(args.max_message_bytes),
                "--max-runtime",
                str(args.max_runtime),
                "--request-interval",
                str(args.request_interval),
            ]
            if args.index_command == "backfill" and args.restart:
                command.append("--restart")
            if args.yes:
                command.append("--yes")
        elif args.index_command == "reconcile":
            command += [
                "--max-folders",
                str(args.max_folders),
                "--max-messages",
                str(args.max_messages),
                "--max-bytes",
                str(args.max_bytes),
                "--max-message-bytes",
                str(args.max_message_bytes),
                "--max-runtime",
                str(args.max_runtime),
                "--request-interval",
                str(args.request_interval),
                "--retention-generations",
                str(args.retention_generations),
            ]
            if args.yes:
                command.append("--yes")
    elif args.mail_command == "learning":
        command += ["training", args.learning_command]
        if args.learning_command in {"feedback", "not-spam", "mixed-senders", "conflicts", "evaluate"}:
            command += ["--limit", str(max(1, args.limit))]
            if args.learning_command == "conflicts" and args.id:
                command += ["--id", args.id]
        elif args.learning_command == "dataset-export":
            command += ["--output", args.output, "--limit", str(max(1, args.limit))]
        elif args.learning_command == "folder-create":
            command += ["--parent", args.parent, "--name", args.name]
            if args.label:
                command += ["--label", args.label]
            if args.yes:
                command.append("--yes")
        elif args.learning_command == "folder-disable":
            command += ["--folder", args.folder]
            if args.yes:
                command.append("--yes")
        elif args.learning_command == "forget-feedback":
            command += [str(args.id)]
            if args.yes:
                command.append("--yes")
    else:
        raise ValueError(f"Unbekanntes Mail-Werkzeug: {args.mail_command}")
    environment = os.environ.copy()
    environment["OPENCLAW_OLLAMA_PRIORITY"] = "interactive"
    environment["OPENCLAW_OLLAMA_SOURCE"] = "openclaw-mail-tool"
    reads_nextcloud = args.mail_command in {
        "status", "doctor", "run", "dry-run", "spam-review", "orders-import"
    } or (args.mail_command == "review" and args.review_command == "suggest")
    return run_mail_child(command, environment, initial, reads_nextcloud=reads_nextcloud)


def handle(args: argparse.Namespace, assistant: Any, emit: Callable[[Any], None]) -> int:
    command = args.mail_command
    if command == "review" and args.review_command == "correct":
        result = assistant.mail_correct_review(
            source=args.source,
            message_id=args.message_id,
            expected_subject=args.expected_subject,
            verdict=args.verdict,
            label=args.label,
            approved=args.yes,
        )
    elif command == "index" and args.index_command == "status":
        result = assistant.mail_index_status()
    elif command == "index" and args.index_command == "doctor":
        result = assistant.mail_index_doctor()
    elif command == "index" and args.index_command == "shadow":
        result = assistant.mail_index_shadow(args.query, limit=args.limit)
    elif command == "index" and args.index_command == "blocked":
        result = assistant.mail_index_blocked(limit=args.limit)
    elif command == "index" and args.index_command == "quarantine":
        result = assistant.mail_index_quarantine(
            candidate_id=args.candidate_id,
            expected_source=args.expected_source,
            expected_message_id=args.expected_message_id,
            expected_sha256=args.expected_sha256,
            approved=args.yes,
        )
    elif command == "move-status":
        result = assistant.mail_move_status()
    elif command == "recent":
        result = assistant.mail_recent_messages(limit=args.limit)
    elif command == "list":
        result = assistant.mail_list_messages(args.folder, limit=args.limit)
    elif command == "search":
        has_attachment = None if args.has_attachment is None else args.has_attachment == "yes"
        result = assistant.mail_search_messages(
            args.query,
            limit=args.limit,
            mode=args.mode,
            context_limit=args.context_limit,
            filters=MailSearchFilters(
                sender=args.sender,
                participant=args.participant,
                after=args.after,
                before=args.before,
                folder=args.folder,
                category=args.category,
                review_reason=args.review_reason,
                has_attachment=has_attachment,
                attachment_type=args.attachment_type,
                tags=tuple(args.tag),
            ),
        )
    elif command == "search-local":
        has_attachment = None if args.has_attachment is None else args.has_attachment == "yes"
        result = assistant.storage.search_mail_lexical(
            args.query,
            filters=MailSearchFilters(
                sender=args.sender,
                participant=args.participant,
                after=args.after,
                before=args.before,
                folder=args.folder,
                category=args.category,
                review_reason=args.review_reason,
                has_attachment=has_attachment,
                attachment_type=args.attachment_type,
                tags=tuple(args.tag),
            ),
            limit=args.limit,
            max_age_seconds=assistant.config.search.mail_projection_max_age_seconds,
            context_limit=args.context_limit,
        )
    elif command == "read":
        result = assistant.mail_read_message(
            args.folder,
            args.message_id,
            expected_subject=args.expected_subject,
        )
    elif command == "reply-draft":
        result = assistant.mail_draft_reply(
            args.folder,
            args.message_id,
            args.body,
            expected_subject=args.expected_subject,
        )
    elif command == "reply-send":
        result = assistant.mail_send_reply(args.draft_id, approved=args.yes)
    elif command == "compose-draft":
        result = assistant.mail_draft_message(args.to, args.subject, args.body)
    elif command == "compose-send":
        result = assistant.mail_send_message(args.draft_id, approved=args.yes)
    elif command == "forward-draft":
        result = assistant.mail_draft_forward(
            args.folder,
            args.message_id,
            args.to,
            args.body,
            expected_subject=args.expected_subject,
        )
    elif command == "forward-send":
        result = assistant.mail_send_forward(args.draft_id, approved=args.yes)
    elif command == "move":
        result = assistant.mail_move_message(
            source=args.source,
            destination=args.destination,
            message_id=args.message_id,
            expected_subject=args.expected_subject,
            dry_run=args.dry_run,
        )
    else:
        raise ValueError(f"Unbekannter direkter Mail-Befehl: {command}")
    emit(result)
    return 0 if result.get("ok") else 1

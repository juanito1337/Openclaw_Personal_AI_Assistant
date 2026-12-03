# Mail diagnostic telemetry lifecycle

## Problem and scope

MailAgent currently attaches productive performance telemetry during construction.
A command observed during doctor or production-check implicitly starts a checkpoint;
the diagnostic has no processing summary to finish it. A later process recovers
that checkpoint as an interrupted mail-agent run although no processing ran.

Only explicit run, drain and spam-review lifecycles should attach the recorder.
Detach it after a recorded completion so later diagnostic commands cannot create
another checkpoint. Keep the existing telemetry format, productive measurements,
disabled-telemetry setting and recovery of genuinely interrupted processing.
Do not turn close into unconditional success or rewrite historical records.

## Acceptance

- Repeated doctor and production-check commands create no processing checkpoint.
- Diagnostics preserve another worker's current checkpoint and historical data.
- Explicit productive/dry runs retain command, phase and completion measurements.
- An unfinished productive run remains recoverable as interrupted.
- A finished run followed by diagnostics remains finished with no new checkpoint.
- Publish reviewed main and deploy through the normal immutable-image installer,
  verified local backup and unchanged health/security gates. Verify actual new
  Mail, Index and Sync results, distinguishing Sync batch checkpoints from full
  completion and retained historical errors from newly produced observations.

## Deployment prerequisite discovered by CI

The first candidate for `4fd79ad` failed the unchanged runtime vulnerability gate
on `CVE-2026-137199:cross-spawn`. Update this dependency through the existing
integrity-locked security overlay to the maintainer's corrected 7.1.1 release,
including its follow-up batch-detection fix. Verify the actual installed copies,
runtime compatibility and unchanged vulnerability gate; do not allowlist the
finding. The telemetry behavior and deployment authorization remain unchanged.

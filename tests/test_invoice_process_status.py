from mail_agent.invoice_process_status import InvoiceProcessStatus, read_process_status


def test_unknown_running_partial_failure_and_stale(tmp_path):
    path = tmp_path / "mail.sqlite"
    assert read_process_status(path, "resource", "Belege", now=100)["state"] == "unknown"
    status = InvoiceProcessStatus(path, "resource", "Belege", clock=lambda: 100)
    status.start()
    status.stage("antivirus", "success")
    status.stage("pdf", "success")
    status.stage("register", "failed", "invoice-register-failed")
    status.finish(False, "invoice-register-failed")
    view = read_process_status(path, "resource", "Belege", now=101)
    assert view["state"] == "failed"
    assert view["stages"]["pdf"]["state"] == "success"
    assert view["stages"]["register"]["state"] == "failed"
    assert view["stages"]["extraction"]["state"] == "unknown"
    assert read_process_status(path, "resource", "Belege", now=90000)["state"] == "stale"
    assert read_process_status(path, "other", "Belege", now=101)["state"] == "unknown"
    assert read_process_status(path, "resource", "Other", now=101)["state"] == "unknown"


def test_dry_run_does_not_write_observations(tmp_path):
    path = tmp_path / "mail.sqlite"
    status = InvoiceProcessStatus(path, "resource", "Belege", dry_run=True)
    status.start()
    status.stage("pdf", "success")
    status.finish(True, "would-archive-invoice")
    assert list(tmp_path.iterdir()) == []

/** Bounded, operator-local progress for the read-only invoice archive check. */
export function progressReader(report) {
  let line = '', overflow = false;
  return chunk => {
    for (const character of String(chunk)) {
      if (character !== '\n') {
        if (line.length < 1024 && !overflow) line += character;
        else { line = ''; overflow = true; }
        continue;
      }
      if (!overflow && line.startsWith('INVOICE_PROGRESS ')) {
        try {
          const { phase, completed, total } = JSON.parse(line.slice(17));
          if (['listing', 'registers', 'comparing'].includes(phase)
              && Number.isSafeInteger(completed) && completed >= 0
              && (phase === 'listing' ? total === null && completed === 0
                : Number.isSafeInteger(total) && total >= completed && total <= 100000)) {
            report({ phase, completed, total });
          }
        } catch { /* Arbitrary stderr is never UI data. */ }
      }
      line = ''; overflow = false;
    }
  };
}

const binding = connection => {
  const archive = connection.invoice_archive ?? {};
  const access = connection.access?.binding ?? {};
  return JSON.stringify([
    connection.account_id, connection.revision, archive.configured, archive.enabled,
    archive.archive_id, archive.account_id, archive.resource_id, archive.folder, archive.file_id,
    access.account_id, access.owner_user_id, access.generation, access.policy_revision,
  ]);
};
const unknown = () => ({ invoice_check: { state: 'unknown', phase: 'listing', completed: 0, total: null } });
export function createInvoiceChecks(execute, { now = Date.now } = {}) {
  const jobs = new Map();
  function prune() {
    for (const [actor, job] of jobs) if (now() - job.started > 300000) jobs.delete(actor);
  }
  function status(actor, connection) {
    prune();
    const job = jobs.get(actor);
    if (connection.connected !== true || !job || job.binding !== binding(connection)) return unknown();
    return { invoice_check: { ...job.progress }, ...(job.result ? { invoice_comparison: { ...job.result } } : {}) };
  }
  function start(actor, connection, request) {
    prune();
    if (connection.connected !== true || !connection.invoice_archive?.configured) return unknown();
    const previous = jobs.get(actor);
    if (previous?.progress.state === 'running') return status(actor, connection);
    // Bound both retained entries and concurrent subprocesses across operators.
    if ([...jobs.values()].some(job => job.progress.state === 'running') || jobs.size >= 16 && !previous) {
      return { invoice_check: { state: 'busy', phase: 'listing', completed: 0, total: null } };
    }
    const job = { binding: binding(connection), started: now(), progress: {
      state: 'running', phase: 'listing', completed: 0, total: null, observed_at: now()/1000,
    } };
    jobs.set(actor, job);
    const read = progressReader(event => {
      if (job.progress.state === 'running') job.progress = { state: 'running', ...event, observed_at: now()/1000 };
    });
    // The executor owns the process deadline. A poll never spawns or retries work.
    Promise.resolve().then(() => execute(connection, request, read)).then(result => {
      const state = result?.state === 'checked' && result.complete === true ? 'completed'
        : result?.state === 'incomplete' ? 'incomplete' : 'failed';
      const code = ['archive-check-timeout', 'archive-check-command-failed'].includes(result?.code)
        ? result.code : 'archive-check-unavailable';
      job.progress = { ...job.progress, state, ...(state === 'failed' ? { code } : {}), observed_at: now()/1000 };
      if (state !== 'failed') job.result = result;
    }).catch(() => { job.progress = { ...job.progress, state: 'failed', observed_at: now()/1000 }; });
    return status(actor, connection);
  }
  return { start, status };
}

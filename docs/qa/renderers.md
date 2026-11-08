# Renderer TC: input / expected / actual

Cycle 1: synthetic DOCX plus a valid one-page backend PDF -> expected PDF/PNG/report and source preservation -> pass.
Backend failure and existing output -> expected no successful new result and original files preserved -> pass.
Malformed PDF -> expected invalid_rendered_pdf and no output; actual Windows temporary-file cleanup masked error.
Fix: bounded in-memory PDF stream; retest passed.
Wrong backend/format and invalid deadlines -> rejection passed.

Cycle 2: partial PDF write followed by injected disk-full -> expected no output; actual partial file survived.
Fix: register the exclusively opened output before copying; retest passed.
Concurrent backend lock -> backend_busy; passed.
Worker deadline -> worker killed and render_timeout; passed.
Backend cleanup checks recorded PID, creation time and process name before terminating.

Nine renderer TCs passed. Mock tests do not prove desktop compatibility.
Empty PDF text is a warning signal (images/drawings may be present).
Meaning/layout/visual review/font substitution remain not_checked in automatic reports.
Windows COM and the optional render extra are required for actual desktop rendering.

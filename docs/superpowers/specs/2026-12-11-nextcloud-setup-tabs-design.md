# Nextcloud setup tabs

Approved by Jan: six tabs — Übersicht, Verbindung, Zugriffe, Dateien, Rechnungen, Talk. Overview opens by default; authentication, notices, errors and status reload stay global. Switching tabs preserves drafts. Overview links reveal their destination. Invoice folder selection returns to invoices.

Approaches: retain the long page (does not solve clutter); separate pages (unnecessary state loss and navigation overhead); persistent panels with tabs (selected). Keep existing forms, authorization and resource availability intact; navigation only toggles wrapper panels. Connection owns diagnostics and account confirmation. Access owns resource preview except during new-account confirmation, which must be reachable in Connection. Responsive tabs support keyboard arrows/Home/End and ARIA. No production deployment is part of this UI implementation.

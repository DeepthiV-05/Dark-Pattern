# Privacy and permissions

The extension scans only when the user opens the popup and clicks Scan current page. It sends extracted visible text and limited surrounding context to the local backend at `127.0.0.1:8001`. It does not intentionally collect form values, passwords, payment information, cookies, or authentication tokens. The current prototype does not persist scan content.

The content script is registered on HTTP/HTTPS pages so it can respond to a user-initiated scan. Chrome's activeTab/scripting permissions are included for popup access and may be reduced after browser verification. Review and narrow permissions before production distribution.

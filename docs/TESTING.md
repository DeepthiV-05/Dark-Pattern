# Testing

From repository root:

```bash
PYTHONPATH=backend pytest backend/tests -q
```

The tests cover health/category endpoints, potential-signal semantics, empty pages, hidden elements, and representative rule matches. Browser-level extension behavior still requires loading the unpacked extension in Chrome with the local backend running.

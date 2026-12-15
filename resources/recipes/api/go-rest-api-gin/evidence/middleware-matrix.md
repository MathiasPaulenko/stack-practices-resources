go=go1.25.14 gin=v1.12.0

| Case | Status | Body | Observed events |
| --- | ---: | --- | --- |
| `no-next` | 200 | `ok` | `middleware-before, middleware-end, handler` |
| `with-next` | 200 | `ok` | `middleware-before, handler, middleware-after` |
| `abort-no-return` | 200 | `` | `middleware-before-abort, middleware-after-abort` |
| `abort-json-return` | 401 | `{"error":{"code":"unauthorized","message":"missing token"}}` | `middleware-before-abort` |
| `scope-order` | 200 | `ok` | `global-before, group-before, route-before, handler, route-after, group-after, global-after` |
| `error-before-response` | 400 | `{"error":{"code":"validation_failed","message":"stable client message"}}` | `` |
| `error-after-response` | 200 | `{"status":"written"}` | `` |
| `error-handler-registered-too-late` | 200 | `` | `` |

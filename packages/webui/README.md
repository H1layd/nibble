# webui 0.1.0

A small local browser UI for bit: labels, text fields, buttons and event callbacks.
The server and HTTP/form handling are bit; the package embeds a small JavaScript
bridge for the browser. No helper processes, external assets or package dependencies.
Importing it opens no sockets. Apache-2.0.

```sh
bitc add webui
```

```bit
use webui;
webui.App APP = webui.create("My application");
fn handle(webui.Event event) {
    if event >> name == "stop" { do(webui.stop(APP)); return "closed"; }
    return "Hello " + (event >> fields >> get("name", ""));
}
host {
    do(APP >> field("name", "Name", "bit") >> button("greet", "Greet") >> button("stop", "Stop"));
    do(webui.serve(APP, 8080, handle, -1));
}
```

Open the printed URL yourself. The package does not launch a browser or shell.
The compiler currently rejects locals/parameters shadowing global names; using
uppercase names for shared application globals avoids collisions with library locals.

## API

- `create(title)` → shared App; no window or listener is created.
- `app >> label(text)`, `field(id,caption,initial)`, `button(id,caption)` return app.
- `html(app)` → complete HTML, without starting a server.
- `serve(app,port,handler,limit)` blocks, binds **127.0.0.1 only**, prints its URL,
  then serves connections sequentially. Handler takes Event and must return string.
  limit is -1 for no request-count limit, 0 to return immediately, or a nonnegative
  connection count (including rejected requests). Ports are 1..65535.
- `stop(app)` requests termination after the current connection; it does not
  interrupt a listener already blocked in accept. Calling it from a button callback
  sends the response and closes the listener cleanly. The same app can be served again.
- Event has `name` (button id) and `fields` (`map(string)`, a snapshot with registered
  initial values overlaid by submitted values). The map is independent of app defaults.

IDs use ASCII letters/digits/underscore/hyphen, 1..64 characters; `event` is reserved.
At most 64 fields/buttons combined. IDs must be unique. Text/attributes are escaped,
callback results go to textContent, not HTML. Callback errors produce generic status
500 and do not expose the error text. Invalid arguments fail through recover.
No automatic rerendering, rich HTML injection, WebSockets, file uploads, window
embedding or JSON dependency in this version. Input values remain in the browser;
a callback's returned message updates the status area. Configure controls before
serve; callbacks may call stop. Concurrent mutation of one app requires synchronization.

## Local HTTP contract

HTTP/1.1 GET / serves the page; POST /event accepts URL-encoded fields and requires
X-Bit-UI: 1. Host must name localhost or 127.0.0.1 with the selected port; a supplied
Origin must match. No CORS allowance; preflights are rejected. Responses disable
caching, framing, external resources and MIME sniffing through headers. These
checks restrict browser cross-site requests; there is no login/authentication for
other local programs and no TLS. This is a local UI, not a public web server.

Headers are limited to 16 KiB, body to 8 KiB, reading to one 5-second monotonic
deadline. Duplicate headers/form fields, transfer encoding, malformed lengths,
unknown events/fields, invalid percent escapes, NUL and noncanonical UTF-8 fail.
Requests close their connection; keep-alive, HTTP/1.0, chunking and pipelining are
not supported. Processing is sequential; slow callbacks block later requests.

## Checks

`python3 tools/test_more_packages.py --compiler /path/to/bitc --stage webui`
installs offline, checks markup/registration and runs a real localhost server
against independent Python HTTP clients, including fragmented input, UTF-8,
origin/host checks, malformed forms, handler failures and graceful stop. A live
browser check also exercised the text field, button, error display and Stop.

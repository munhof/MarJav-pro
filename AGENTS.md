# Repository Guidelines

## Project Structure

This repository is a small, static browser application. `index.html` contains the interface and application shell. Feature logic lives in `modulo1-importar-precios.js`, `modulo1-listas.js`, and `modulo4-gastos.js`; `sw.js` implements offline caching. `manifest.json` and `icon-192.png` / `icon-512.png` provide the PWA metadata and icons. There is no separate source, test, or asset directory, and no package manager configuration.

## Build, Run, and Development

There is no build step. Serve the repository root over HTTP to test browser features such as the service worker (opening the HTML as a local file is insufficient). For example:

```sh
python3 -m http.server 8000
```

Then open `http://localhost:8000/`. Stop the server with Ctrl-C. After changing cached files, update the cache version in `sw.js` when needed so browsers fetch the new assets.

## Coding Style

Use the existing vanilla JavaScript and HTML patterns; avoid adding frameworks or build tooling for small changes. JavaScript uses four-space indentation, semicolons, and Spanish identifiers for application-specific functions and data. Keep feature changes in the corresponding `modulo*.js` file and preserve any names or globals referenced from `index.html`. Match the surrounding HTML and CSS style when editing the large page.

## Testing

No automated test framework or coverage requirement is configured. For each change, serve the app locally and exercise the affected workflow in a browser. Check the browser console for errors; for PWA or offline changes, also verify service-worker registration and the relevant cached behavior.

## Commits and Pull Requests

The available Git history contains generic “Add files via upload” messages, so it does not establish a commit convention. Use a short, action-oriented message that describes the change (for example, `Fix price list import validation`). Pull requests should explain the user-visible change and how it was checked; include screenshots for visible interface changes and link a related issue when one exists.

## Configuration and Data

Keep deployment configuration and application data handling consistent with the current static setup. Do not commit credentials or real customer or financial data; use fictional examples when demonstrating workflows.

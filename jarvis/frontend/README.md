# JARVIS web page

React 19 with Vite. Needs Node.js 20.19+ or 22.12+, and the server at http://localhost:8001 (another address: set `VITE_API_BASE_URL` in `.env`).

```bash
npm ci
npm run dev       # http://localhost:5173
npm run build
npm run preview   # http://localhost:4173, what the start scripts use
npm run lint
npm test
```

The server only accepts pages from ports 5173 and 4173, so Vite stops when the port is taken instead of using the next one.

- `src/services/`: calls to the server, the chat stream, speech and desktop alerts
- `src/context/`: shared state
- `src/components/`: the pages and panels

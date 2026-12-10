# ZombieCoder — Mission Barisal

শূন্য-নির্ভরতা (zero-dependency) Node.js গেটওয়ে — এজেন্ট, MCP টুল আর
OpenAI-সামঞ্জস্য ক্লায়েন্টদের জন্য। একটা প্রসেস OpenAI চ্যাট API (`/v1`),
মিশন (`/v1/mission`), WebSocket আর (ঐচ্ছিক) Unix সকেট পরিবেশন করে।
প্রোভাইডার-নিরপেক্ষ: মডেল একটা কম্পোনেন্ট — প্রমাণ + যাচাই-ই কর্তৃপক্ষ,
মডেল নয়।

এই ফাইলের প্রতিটা দাবি হয় রেপোর কোনো কমান্ড দিয়ে যাচাই করা, নয়তো
`UNVERIFIED` লেখা। যাচাই হয়নি — এমন ধাপকে কাজ করে বলে দেখানো হয়নি।

---

## দরকার যা যা

- **Node.js 24 বা তার নতুন** — `node:sqlite` বিল্ট-ইন, কোনো npm
  ডিপেন্ডেন্সি ইনস্টল করতে হয় না। যাচাই: `node -v`।
- Linux x86_64 (এই ফাইলের যাচাই এই হোস্টেই করা)।
- `git`, `curl`।
- মডেলের জন্য একটা OpenAI-সামঞ্জস্য `/v1` এন্ডপয়েন্ট — যেমন llama.cpp
  (`llama-server`), অথবা Ollama (`localhost:11434`)।
- TLS এজের জন্য ঐচ্ছিক: Caddy (নিচে দেখো — ইনস্টল ধাপ UNVERIFIED)।

---

## এক ক্লিকে ডাউনলোড

```bash
git clone https://github.com/sahonsrabon40-design/zombie.git
cd zombie
```

এরপর এই ফাইলের ধাপগুলো একে একে চালাও — ডাউনলোডের পর আর কোনো
ডাউনলোড লাগে না, `npm install` লাগে না।

---

## প্রক্সি ইনস্টল — Caddy ("KD proxy" = Caddy)

গেটওয়ে নিজে শুধু loopback HTTP চালায় (ডিফল্ট `127.0.0.1:5050`)।
TLS বাইরের এজে শেষ হয় — Caddy-তে। রেপোতে তৈরি টেমপ্লেট আছে:

```bash
cat deploy/Caddyfile.template
```

ন্যূনতম কাজের Caddyfile (টেমপ্লেট থেকেই — `{$...}` Caddy নিজে env থেকে পড়ে):

```caddyfile
{
	http_port {$CADDY_HTTP_PORT}
	https_port {$CADDY_HTTPS_PORT}
}

https://{$MAIN_HOST} {
	tls internal
	route {
		@admin path /admin* /api/admin*
		respond @admin 404
		reverse_proxy 127.0.0.1:{$PORT} {
			header_up Host {host}
			header_up X-Real-IP {remote_host}
			flush_interval -1
		}
	}
}
```

মানে: `/admin*` আর `/api/admin*` এজেই 404 পায় — কখনো API-তে যায় না।
বাকি সব গেটওয়েতে প্রক্সি হয়। `TLS_MODE=internal` মানে Caddy-র লোকাল
CA (অফলাইন self-signed loopback)।

```bash
# UNVERIFIED — এই যাচাই-হোস্টে Caddy ইনস্টল নেই, তাই ইনস্টল/validate
# চালানো হয়নি। Caddy-র অফিসিয়াল নির্দেশে ইনস্টল করো, তারপর
# (`.env` শেল থেকে সোর্স করবে না — `.env.example`-এর `<...>`
# প্লেসহোল্ডার bash-এ ভাঙে; গেটওয়ে নিজে `.env` পড়ে):
CADDY_HTTP_PORT=80 CADDY_HTTPS_PORT=443 MAIN_HOST=127.0.0.1 PORT=5050 \
  caddy validate --config deploy/Caddyfile.template
CADDY_HTTP_PORT=80 CADDY_HTTPS_PORT=443 MAIN_HOST=127.0.0.1 PORT=5050 \
  caddy reload --config deploy/Caddyfile.template
```

---

## কনফিগার করা

```bash
cp .env.example .env
nano .env
```

`.env` কখনো কমিট করবে না (`.gitignore`-এ আছে)। আর `.env` শেল থেকে
সোর্স করবে না (`set -a; . ./.env`) — `.env.example`-এর `<...>`
প্লেসহোল্ডার (যেমন `OPENCODE_API_KEY=<YOUR_OPENCODE_API_KEY>`) bash-এ
সিনট্যাক্স এরর দেয়; গেটওয়ে নিজে `.env` পড়ে (বুট ধাপ "env")। যে
সেটিংগুলো আসলেই বদলাতে হয়:

| সেটিং | মানে | বদলাতে হবে? |
|---|---|---|
| `PORT` | গেটওয়ের পোর্ট — **env-এর পোর্টই একমাত্র পোর্ট** | ডিফল্ট `5050`; বদলালে এখানেই বদলাবে |
| `BIND_HOST` | বাইন্ড ঠিকানা | ডিফল্ট `127.0.0.1` (loopback); ইন্টারনেটে খুলবে না |
| `CUSTOM_PROVIDER_1_ENABLED` | llama.cpp এন্ডপয়েন্ট চালু করবে কিনা | `true` বসাতে হবে |
| `CUSTOM_PROVIDER_1_URL` | llama.cpp-র `/v1` URL (শেষে `/v1` থাকতেই হবে) | হ্যাঁ — যেমন `https://gpu.zombiecoder.my.id/v1` |
| `CUSTOM_PROVIDER_1_KEY` | ওই এন্ডপয়েন্টের চাবি | হ্যাঁ — তুমি নিজে বসাবে, কখনো রেপোতে নয় |
| `CUSTOM_PROVIDER_1_MODELS` | মডেলের নাম, কমা দিয়ে (আসল নাম — সার্ভার-সাইডেই থাকে) | হ্যাঁ |
| `CUSTOM_PROVIDER_1_PRIORITY` | প্রোভাইডার প্রায়োরিটি (ছোট সংখ্যা আগে) | ঐচ্ছিক |
| `ZC_MODEL` | ডেপ্লয়মেন্ট মডেল override | ঐচ্ছিক — `.env.example`-এ নেই, কোডে পড়া হয় |

বাকি সব — Ollama, Groq, Gemini, OpenCode, MCP, লক, ক্যাশ —
ডিফল্টেই চলে; চাবি ছাড়া সেই প্রোভাইডার বন্ধ থাকে, সার্ভার থামে না।

---

## ডাটাবেজ সিড — একটাই DB, একটাই সিড

প্রথম বুটে `start.js` দেখে DB ফাইল নেই, তখন নিজে `DB_BOOTSTRAP=1`
বসিয়ে `data/models.db` তৈরি করে আর সিড করে। হাতে কিছু করতে হয় না।

- সিডের উৎস দুইটা: **ENV** (প্রোভাইডার + মডেল) আর **এজেন্ট ফাইল**
  (`agent/*.js` + `lib/foundation/personas/*.json` — ৯ পারসোনা)।
- বুটস্ট্র্যাপ ENV পড়ে DB-তে স্টোর করে — এনভায়রনমেন্টে স্টোর করে না।
- **DB-ই রানটাইমের সত্য, ফাইল শুধু সিড।** বুট শুধু ভাঙা জিনিস
  মেরামত করে (persona==expertise); অ্যাডমিনের মডেল/প্রায়োরিটি/
  পারসোনা কখনো মুছে লেখে না। অ্যাডমিনের লেখা DB-তে যায়।

যাচাই (সার্ভার চলার পর):

```bash
node -e 'const {DatabaseSync}=require("node:sqlite");const db=new DatabaseSync("data/models.db",{readOnly:true});console.log("agents:",db.prepare("SELECT COUNT(*) AS n FROM agents").get().n);console.log(db.prepare("SELECT id,alias FROM agents").all())'
```

আশা করা আউটপুট: `agents: 9` — আর `alias` কলামে শুধু alias
(যেমন `code-arch`)। খেয়াল করো: DB-র `model` কলামে আসল মডেল নাম
থাকে — সেটা সার্ভার-সাইডের সত্য, ক্লায়েন্টের চোখে পড়ে না; ক্লায়েন্ট
শুধু `alias` দেখে (প্রমাণ: নিচে `/v1/models` চেক)।

---

## মডেল, এজেন্ট, পারসোনা

### মডেল

- মডেল আসে ENV থেকে (`CUSTOM_PROVIDER_<N>_MODELS` বা অন্য প্রোভাইডারের
  `_MODELS`), বুটে DB-র `models` টেবিলে সিড হয়।
- ক্লায়েন্ট শুধু **alias** দেখে — যেমন `code-arch`। আসল মডেল নাম
  (`modelReal`) সার্ভার-সাইডেই থাকে; রেসপন্স, লগ, এরর, স্ট্রিমিং —
  কোথাও বাইরে যায় না। `/v1/models` শুধু alias-এর তালিকা দেয়, আর
  বন্ধ প্রোভাইডারের মডেল দেয় না।
- মডেল না পেলে গেটওয়ে চুপচাপ অন্য মডেল ধরে না — সরাসরি ব্যর্থ হয়
  (fail-closed)।

### এজেন্ট (৯টা)

| ID | ডোমেইন | Alias (ক্লায়েন্ট যা দেখে) |
|---|---|---|
| `code-guru` | architecture | `code-arch` |
| `bug-hunter` | debugging | `debug-reasoning` |
| `security-hero` | security | `sec-guard` |
| `perf-wizard` | performance | `perf-tune` |
| `doc-king` | documentation | `doc-scribe` |
| `qa-tyrant` | quality | `qa-gate` |
| `team-heart` | general | `team-sync` |
| `customer-experience-specialist` | customer-experience | `cx-care` |
| `ecommerce-operations-analyst` | ecommerce-operations | `ecom-ops` |

### পারসোনা

- পারসোনা ডোমেইন-ভিত্তিক (`lib/foundation/personas/*.json` — domain,
  triggers, forbidden, modelId=alias, modelReal=আসল নাম)।
- চ্যাট DB পারসোনা ব্যবহার করে; DB রো মুছলে ফাইল পারসোনায় ফিরে যায়;
  DB রো থাকলে ফাইল নয়, DB-ই জেতে।
- অ্যাডমিন পারসোনা/মডেল বদলাতে পারে (`POST /api/admin/agents` —
  admin-only) — পরের চ্যাট থেকেই কাজ করে, রিস্টার্ট লাগে না।

---

## চালু করা

```bash
node start.js --start-all -s
```

`start.js` প্রতিবার `dist/` আবার বানায় (`package.json`-সহ) আর সেখান
থেকে সার্ভার চালায়। `api.js` বুট ধাপেই `.env` নিজে পড়ে — শেল থেকে
export করতে হয় না। সার্ভার `http://127.0.0.1:5050`-এ ওঠে। সরাসরি
বিকল্প (dist ছাড়া, একই বুট):

```bash
node api.js
```

প্রথম বুটে লগে একবার অ্যাডমিন চাবি ছাপা হয় — **সেভ করে রাখো, আর
দেখাবে না**:

```text
[BOOT] auth        admin user created — SAVE THIS KEY, it is shown once:
[BOOT] auth        ADMIN_API_KEY=zc_<64 hex>
```

এই চাবিই `x-api-key` হেডারে যায় (অ্যাডমিন কলগুলোতে)। নতুন ইউজার
বানাতে: `POST /api/admin/users` (admin-only)।

---

## হেলথ চেক

```bash
curl -s http://127.0.0.1:5050/health
```

আশা করা আউটপুট (`/health` আর `/` — এই দুটো রুটই পাবলিক, চাবি লাগে না):

```json
{"ok":true,"version":"3.2.1","port":5050,"servedModels":6,"agents":9,"providers":{}}
```

`servedModels` = সিড হওয়া মডেলের সংখ্যা (এখানে ৬ — `CUSTOM_PROVIDER_1_MODELS`-এর
৬টা; প্রোভাইডার অনুযায়ী বদলায়), `agents` = ৯। বাকি সব রুটে চাবি
লাগে — চাবি ছাড়া ৪০১।

ট্রাস্ট হেডারও যাচাই করো (প্রতিটা রেসপন্সে থাকে, মালিকের নাম থাকে না):

```bash
curl -s -D - http://127.0.0.1:5050/health -o /dev/null
```

দেখবে: `x-zombiecoder-version`, `x-zombiecoder-server: ZombieCoder`,
`x-content-type-options: nosniff`,
`strict-transport-security: max-age=31536000; includeSubDomains`।

---

## TLS হ্যান্ডশেক যাচাই

গেটওয়ে নিজে plain HTTP (loopback)। TLS শেষ হয় Caddy এজে
(`tls internal` — Caddy-র লোকাল CA)। Caddy চালু থাকলে:

```bash
# UNVERIFIED — এই যাচাই-হোস্টে Caddy ইনস্টল নেই, তাই চালানো হয়নি।
curl -s https://localhost/health
openssl s_client -connect localhost:443 -servername localhost </dev/null 2>/dev/null | grep "Verify return code"
```

আশা করা ফল: `curl` 200 দেয়, `Verify return code: 0 (ok)`।
Caddy-র লোকাল root CA সিস্টেমে trust করা থাকলে `-k` ছাড়াই চলে;
না থাকলে `curl` সার্টিফিকেট এরর দেবে — সেটা গেটওয়ের দোষ নয়,
CA trust-এর ব্যাপার।

---

## MCP — সত্যিটা

সৎভাবে বলি: এই গেটওয়ে **আজ HTTP `/mcp` JSON-RPC সার্ভার দেয় না**
(ওই রুট নেই — `POST /mcp` 404 দেয়), আর **MCP-over-UDS এখনো ওয়্যার
হয়নি** (UDS ডিফল্ট বন্ধ; চালু করলেও প্রতিটা লাইনে JSON-RPC এরর
`-32601 "mcp-over-uds-not-enabled"` ফেরে)।

বুটে তৈরি `.missionbarisal/mcp-config.json` UDS সকেট আর
`http://localhost:5157` দেখায় — কিন্তু ওই দুটোর কোনোটাই ডিফল্টে
কিছু পরিবেশন করে না (5157-এ কিছু শোনে না)। এটা খোলা সিদ্ধান্ত
(UDS বাঁধবে, নাকি কনফিগ থেকে সরাবে) — এডিটর কানেক্ট ফ্লো তাই
**UNVERIFIED**। একই অসংগতি `GET /api/config/mcp`-এও আছে: ওর
`transport.url` `https://127.0.0.1/mcp` দেখায়, অথচ ওই রুট নেই —
কোডের বাগ, ঠিক করা বাকি।

### যা আসলেই কাজ করে — WebSocket MCP

WS আপগ্রেড `/` বা `/ws`-এ, auth আগে (আপগ্রেড রিকোয়েস্টেই `x-api-key`
হেডার; চাবি ছাড়া 401)। মেসেজ JSON টেক্সট ফ্রেম:
`{type:"mcp", id, tool, args}` → `{type:"mcp_result", id, content}`।
`chat` মেসেজও চলে (`delta` ফ্রেম + `response_done`)।

কাজের উদাহরণ (Node — zero-dependency, `node:net` + `node:crypto`):

```bash
cat > /tmp/ws-mcp.js <<'EOF'
const net = require("node:net");
const crypto = require("node:crypto");
const KEY = process.env.ADMIN_KEY; // বুট লগের অ্যাডমিন চাবি
const key = crypto.randomBytes(16).toString("base64");
const sock = net.connect(5050, "127.0.0.1", () => {
  sock.write(
    "GET /ws HTTP/1.1\r\nHost: 127.0.0.1:5050\r\n" +
    "Upgrade: websocket\r\nConnection: Upgrade\r\n" +
    "Sec-WebSocket-Key: " + key + "\r\nSec-WebSocket-Version: 13\r\n" +
    "x-api-key: " + KEY + "\r\n\r\n");
});
let buf = Buffer.alloc(0), upgraded = false;
sock.on("data", (c) => {
  buf = Buffer.concat([buf, c]);
  if (!upgraded) {
    const end = buf.indexOf("\r\n\r\n");
    if (end === -1) return;
    console.log(buf.subarray(0, end).toString().split("\r\n")[0]); // HTTP/1.1 101
    upgraded = true; buf = buf.subarray(end + 4);
    const payload = Buffer.from(JSON.stringify({type:"mcp",id:1,tool:"get_time",args:{}}));
    const mask = crypto.randomBytes(4);
    const header = Buffer.from([0x81, 0x80 | payload.length]);
    const masked = Buffer.from(payload);
    for (let i = 0; i < masked.length; i++) masked[i] ^= mask[i % 4];
    sock.write(Buffer.concat([header, mask, masked]));
  } else if (buf.length > 2) {
    const len = buf[1] & 0x7f;
    if (buf.length >= 2 + len) {
      console.log(buf.subarray(2, 2 + len).toString()); // {"type":"mcp_result","id":1,...}
      process.exit(0);
    }
  }
});
setTimeout(() => { console.error("TIMEOUT"); process.exit(1); }, 5000);
EOF
ADMIN_KEY='zc_...' node /tmp/ws-mcp.js
```

### গেটওয়ে MCP ক্লায়েন্ট হিসেবে (এক্সটার্নাল সার্ভার)

গেটওয়ে নিজে এক্সটার্নাল MCP সার্ভারের ক্লায়েন্ট হতে পারে:

```bash
# তালিকা (যেকোনো অথেনটিকেটেড ইউজার; অ্যাডমিন পুরো শেপ পায়)
curl -s http://127.0.0.1:5050/api/mcp-clients -H "x-api-key: $ADMIN_KEY"

# লাইভ MCP কনফিগ (admin-only)
curl -s http://127.0.0.1:5050/api/config/mcp -H "x-api-key: $ADMIN_KEY"

# রিমোট সার্ভার যোগ করা (admin-only; URL-এ SSRF গার্ড আছে)
curl -s -X POST http://127.0.0.1:5050/api/mcp-remote/add \
  -H "x-api-key: $ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"url":"https://example.com/mcp","name":"example"}'
```

---

## টার্মিনাল কমান্ড — সিস্টেম চেক করা

চাবি শেলে বসিয়ে নাও (বুট লগের অ্যাডমিন চাবি):

```bash
ADMIN_KEY='zc_...'
```

### চ্যাট — non-streaming

```bash
curl -s http://127.0.0.1:5050/v1/chat/completions \
  -H "x-api-key: $ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"agentId":"code-guru","messages":[{"role":"user","content":"Say hello"}]}'
```

- `agentId` ঐচ্ছিক — না দিলে কিওয়ার্ড রাউটিং হয় (যেমন "architecture"
  লিখলে `code-guru`)।
- `model` ফিল্ড ক্লায়েন্ট দিলে গেটওয়ে alias ধরে resolve করে —
  রাউটিং কিওয়ার্ড/agentId দিয়ে হয় যখন `model` দেওয়া হয় না।
  অজানা alias বা আসল নাম দিলে ৪০৪ `model_not_found` — চুপচাপ
  অন্য মডেল বসানো হয় না। রেসপন্সের `model` ফিল্ডে alias থাকে
  (যেমন `code-arch`), আসল নাম কখনো নয়।
- রেসপন্সে থাকে: `id`, `object: "chat.completion"`, `created`
  (unix সেকেন্ড), `model` (alias), `choices[0].message.content`,
  `usage` (prompt/completion/total — প্রোভাইডার জানালে তার সংখ্যা,
  না জানালে গেটওয়ের সৎ অনুমান), `agentId`, `domain`, `verification`
  (এক-এজেন্ট যাচাই), `callsUsed`; টুল চললে `choices[0].message.tool_calls`
  (OpenAI আকৃতি — আসলে চলা টুলের নাম/args/call id)।
- **OpenAI থেকে পার্থক্য (সৎভাবে):** `temperature`/`top_p`/`max_tokens`
  এখন SSOT বাউন্ডে যাচাই হয়ে প্রোভাইডারে যায় (সীমার বাইরে ৪০০,
  চুপচাপ clamp নয়); ক্লায়েন্টের `system` মেসেজ এখনো ব্যবহার হয়
  না (গেটওয়ে নিজের সিস্টেম প্রম্পট বানায় — persona + identity +
  context pack; ক্লায়েন্টের system কখনো persona ওভাররাইড করে না);
  এরর এখন OpenAI আকৃতি `{error:{message,type,param,code}}`;
  `/v1/completions` (legacy) + `/v1/embeddings` আছে; `/v1/audio/*`
  রুট আছে কিন্তু ৫০১ fail-closed — কোনো অডিও-সক্ষম প্রোভাইডার
  বা অ্যাডাপ্টার এই ডিপ্লয়মেন্টে নেই; `POST /mcp` আছে
  (গেটওয়ে-নেটিভ MCP-over-HTTP); `POST /api/chat/upload` আছে
  (multipart ফাইল আপলোড, চ্যাটে attachment হিসেবে)।

### চ্যাট — streaming (SSE)

```bash
curl -s -N http://127.0.0.1:5050/v1/chat/completions \
  -H "x-api-key: $ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"agentId":"code-guru","messages":[{"role":"user","content":"Say hello"}],"stream":true}'
```

আউটপুট `data: {...}` লাইনে আসে, শেষে `data: [DONE]`। টোকেন বাফার
করে স্যানিটাইজ করা হয় (আসল মডেল নাম লিক হতে পারে না); ভুল ইনপুটে
200 + এরর নয় — JSON 400 আসে (ভ্যালিডেশন 200 লেখার আগেই হয়)।

### মিশন — একাধিক এজেন্ট

```bash
curl -s http://127.0.0.1:5050/v1/mission \
  -H "x-api-key: $ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"input":"Review this code for a design pattern issue and a security issue"}'
```

মিশন: সর্বোচ্চ ৪ এজেন্ট, বাজেট 5N+2 কল, ডিবেট + challenge রাউন্ড,
combiner (qa-tyrant) চূড়ান্ত উত্তর দেয়। ডিবেটের উত্তর আর ফেলা হয়
না — পরের রাউন্ডে আর combiner-এ যায়। রেসপন্সে চূড়ান্ত উত্তর +
কত কল খরচ হলো থাকে। সিঙ্গেল-এজেন্ট কলে ডিবেট হয় না, কিন্তু
লাইন-নম্বর/পাথ/টেস্ট যাচাই হয়।

### মডেল তালিকা (alias-শুধু)

```bash
curl -s http://127.0.0.1:5050/v1/models -H "x-api-key: $ADMIN_KEY"
```

আসল মডেল নাম এই রেসপন্সে কখনো থাকে না। বন্ধ প্রোভাইডারের মডেল
তালিকায় আসে না।

### প্যারামিটার — কী করে

| প্যারামিটার | কোথায় | কী করে |
|---|---|---|
| `messages` | chat | আবশ্যিক — `{role:"user", content:"..."}` এর অ্যারে; সর্বোচ্চ ১০ টার্ন / ৬০০০ অক্ষর হিস্ট্রি (পুরনো আগে বাদ, নতুন কখনো বাদ নয়) |
| `agentId` | chat / connect | ঐচ্ছিক — কোন এজেন্ট উত্তর দেবে; না দিলে কিওয়ার্ড রাউটিং |
| `stream` | chat | `true` হলে SSE স্ট্রিম, নইলে JSON |
| `input` | mission | আবশ্যিক — মিশনের কাজ (বা `messages`-এর শেষ ইউজার মেসেজ) |
| `budget` | mission | ঐচ্ছিক — কল বাজেট; ০ মানে সীমাহীন নয়, ডিফল্ট বাজেটই চলে |
| `temperature` / `top_p` / `max_tokens` | chat | SSOT বাউন্ডে যাচাই হয়ে প্রোভাইডারে যায় (`CHAT_*_MAX` — temperature ০–২, top_p ০–১, max_tokens ১–৮১৯২); সীমার বাইরে ৪০০, চুপচাপ clamp নয় |
| `model` | chat | alias ধরে resolve — অজানা alias/আসল নাম ৪০৪ `model_not_found`; না দিলে রাউটিং কিওয়ার্ড/agentId দিয়ে |

---

## পুরো সিস্টেম যাচাই করা

```bash
bash tools/run-all-tests.sh   # গোনা স্যুট: ৩,৫৯১ assert, ০ fail, ৬৬ ফাইল OK
node tools/live-boot-check-ar.js  # আসল সার্ভার বুট করে প্রমাণ: LIVE_BOOT_AR_OK
```

লাইভ-বুট চেক যা প্রমাণ করে: বুটে রিটেনশন চলে, ৪ ট্রাস্ট হেডার
আছে + মালিকের নাম নেই, হ্যান্ডশেক 200, লিক-লেখা 403, পরিষ্কার
লেখা 200, চ্যাট 200 (প্রম্পট ৬০০০ বাজেটের ভেতরে + পারসোনা আছে),
`/v1/models` alias-শুধু, চাবি ছাড়া অ্যাডমিন রুট 401।

---

## রেপো কাঠামো

| পাথ | কাজ |
|---|---|
| `api.js` | পাতলা এন্ট্রি — HTTP রাউটিং, auth গেট, বুট |
| `start.js` / `start.sh` | বুট, dist rebuild, DB bootstrap সিদ্ধান্ত — `node start.js --start-all -s`-ই চালুর পথ; `node api.js` সরাসরি বিকল্প |
| `agent/` | ৯ এজেন্ট ফাইল (পারসোনা inline) |
| `lib/` | ফাউন্ডেশন — env, auth, পাথ, সেশন, অ্যাডমিন রুট |
| `modules/` | কাজের মডিউল — মিশন, টুল, কনটেক্সট, MCP, CORS, পুশার |
| `provider/` | প্রোভাইডার অ্যাডাপ্টার, মডেল রেজিস্ট্রি, হেলথ |
| `transport/` | ট্রান্সপোর্ট অ্যাডাপ্টার, WebSocket, UDS, gRPC (reference-only) |
| `normalizer/` | প্রোভাইডার রেসপন্স নরমালাইজেশন |
| `deploy/` | Caddy টেমপ্লেট, এজ ইনস্টল |
| `external-mcp/` | এক্সটার্নাল MCP সার্ভার (গেটওয়ে ক্লায়েন্ট হিসেবে) |
| `universal-adapter/` | অ্যাডাপ্টার — মূল সার্ভার ছোঁয় না; মূল সিস্টেমের পরে আসে |
| `scripts/` | ইনস্টল/ভেরিফাই/বিল্ড স্ক্রিপ্ট |
| `skills/` | স্কিল ডেটা (`skills.db` বাইনারি — আলাদা করে নিতে হয়, নিচে দেখো) |
| `tests/` / `tools/` | টেস্ট স্যুট, লাইভ-বুট চেক, চেকার |
| `document/` | মাত্র ৪ ডক — `INDEX.md`, `RUNBOOK.md`, `STATUS.md`, `FEATURE-GAP-CHECK.md` |

---

## জানা সীমা (UNVERIFIED — যাচাই হয়নি)

- **লাইভ মডেল উত্তর**: মডেল সার্ভার ডাউন থাকায় (Cloudflare ১০৩৩)
  এই README-র চ্যাট/মিশন উদাহরণ ক্যানড প্রোভাইডারে যাচাই করা।
  আসল মডেল দিয়ে উত্তর যাচাই হয়নি — `CUSTOM_PROVIDER_1_KEY` বসিয়ে
  নিজে চালিয়ে দেখো।
- **Caddy / TLS**: এই হোস্টে Caddy নেই — ইনস্টল, `caddy validate`,
  TLS হ্যান্ডশেক চালানো হয়নি।
- **লাইভ DuckDuckGo সার্চ**: ক্যানড সার্ভারে যাচাই; আসল DuckDuckGo-তে নয়।
- **অটো-SSOT**: refresh/regenerate এন্ডপয়েন্ট নেই (আংশিক)।
- **অ্যাডমিন প্যানেল** (`public/admin.html`): ডেড কোড, ওয়্যার হয়নি।
- **MCP-over-HTTP / MCP-over-UDS এডিটর কানেক্ট**: ওপরে লেখা আছে —
  আজ কাজ করে না; WebSocket MCP-ই কাজের পথ।
- **ব্রিজ OS-এন্ট্রি**: মোছা হয়েছে (২০২৬-১২-১০) — ব্রিজ নেই,
  `spawnLlamaServer()`-ও নেই; llama.cpp (custom_1) + Ollama-ই প্রোভাইডার।
- **স্কিল ডাটাবেজ (`skills/skills.db`)**: ৮.৯ MB বাইনারি ফাইল — এই পুশে
  আসেনি (পুশ-রুট শুধু UTF-8 নেয়)। গেটওয়ে এটা ছাড়াই বুট হয়, চ্যাট/মিশন
  চলে; শুধু MCP/CLI স্কিল-খোঁজার সময় লাগে। নিতে হলে:
  `node scripts/import-skills-db.js --source <অন্য কপির পথ>/skills.db` —
  অথবা Zombie-Coder চেকআউট থেকে কপি করে git দিয়ে পুশ করো।
- **ইন্টারনেটে খুলবে না**: auth ছাড়া `/v1` খোলা নয়।

---

## প্রমাণের নিয়ম

এই ফাইলের দাবি একটাই নিয়ম মানে: পাথ, কমান্ড আউটপুট, বা HTTP
স্ট্যাটাস — নইলে `UNVERIFIED`। ভেরিফিকেশন স্ক্রিপ্ট না দেখে সবুজ
লাইন ছাপে না।

প্রজেক্ট: Mission Barisal। লেখক: Sahon Srabon।

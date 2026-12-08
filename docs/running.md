# Running it for real

This is for the real service, which needs Core.Users. To only try the voices, use `./trial.sh` (see the
[README](../README.en.md#try)). **Never use `trial.sh` for the real service**: it needs no login.

```mermaid
flowchart TD
    A["1 Install"] --> B["2 Set .env<br/>Jwt__Key, CoreUsers__BaseUrl"]
    B --> C["3 Download<br/>the voices"]
    C --> D["4 Start the service"]
    D --> E{"5 /health/ready<br/>says Healthy?"}
    E -- No --> F["Find the engine<br/>and the reason<br/>in the log"]
    F --> D
    E -- Yes --> G["6 Add the page<br/>to Core.Users"]
    G --> H(["7 Sign in"])
```

**1. Install**, with Python 3.12 (misaki, for English, does not take 3.13):

```bash
python3.12 -m venv .venv
.venv/bin/pip install -e '.[dev]'
```

**2. Set it up.** Copy the example, unless you already have a `.env`:

```bash
cp -n .env.example .env
```

Every setting is in `.env.example`. In `.env`, set:

- **`Jwt__Key`**, the same key as Core.Users. It is the only required one. Never commit `.env`.
- **`CoreUsers__BaseUrl`**, wherever real people sign in. Without it, a closed session works until its token expires
  (7 days for a TV).

**3. Download the voices**, the first time and after an update. Each file is checked:

```bash
.venv/bin/python -m speech_api.models
```

**4. Start the service.** It answers only this machine until you change `Speech__Host`:

```bash
.venv/bin/python -m speech_api
```

**5. Check it:**

```bash
curl http://localhost:10211/health/ready
```

✅ `"status":"Healthy"`. `Degraded` means that some engines can't be used (their files are missing, for example), and
`Unhealthy` (503) that none can.

**6. Let people sign in on the page.** The page sends the password straight to Core.Users, as the other webs do.

- Core.Users must have the page's address in its `Cors:AllowedOrigins`. Its dev settings already have
  `http://localhost:10211`. `http://127.0.0.1:10211` counts as another address.
- **On a real machine**, add the page's real address to that machine's `Cors__AllowedOrigins`, and only if staff will use
  the page: Keycloak sign-in uses the same list to decide where it may send people back.
- Set `Auth__BaseUrl` if browsers reach Core.Users at another address than `CoreUsers__BaseUrl`.
- Login through Keycloak is not supported yet.

**7. Open <http://localhost:10211>** (on a real machine, its own address) and sign in. ✅ You can type a text. A complete
login with the real Core.Users has not been tested yet.

## Good to know

- Resource use has not yet been measured for this Free edition. Test on the target server before real use.
- `Speech__Docs=true` opens `/docs` and `/openapi.json` (development only).
- Run the tests with `.venv/bin/python -m pytest`. They take about three minutes with the voices downloaded.

## Port

**10211**: 10xxx is this project's thousand; block 21 is the next available system block, and 1 means API.
It is in DocShop's `reference/port-register.md`: check there before you choose or change a port, because one with nothing
listening may still be taken. DocShop's `ports.sh` reads only `launchSettings.json`, so it does not see this project.

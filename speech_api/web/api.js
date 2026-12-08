// Talks to this service and, for the login, to Core.Users as the ecosystem's other webs do: the password never passes
// through this service, so Core.Users sees who is really trying to log in.

const TOKEN_KEY = 'ecosystem.token';
let settings = { loginUrl: '', trialToken: null, version: '' };
let token = null;

export class ApiError extends Error {
  constructor(code, status = 0, args = {}) {
    super(code);
    Object.assign(this, { code, status, args });
  }
}

async function problem(response) {
  const body = await response.json().catch(() => ({}));
  return new ApiError(body.code ?? `HTTP_${response.status}`, response.status, body.args ?? {});
}

// An aborted request keeps its own error, so that it can be told from a failed one.
async function ask(url, options) {
  try {
    return await fetch(url, options);
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new ApiError('UNREACHABLE');
  }
}

export async function start() {
  const response = await ask('settings.json', { cache: 'no-store' });
  if (!response.ok) throw await problem(response);
  settings = await response.json();
  token = settings.trialToken;
  if (!token) {
    try { token = localStorage.getItem(TOKEN_KEY); } catch { /* log in again */ }
  }
  return { trial: Boolean(settings.trialToken), loggedIn: Boolean(token), version: settings.version };
}

function keep(value) {
  token = value;
  try {
    if (value) localStorage.setItem(TOKEN_KEY, value);
    else localStorage.removeItem(TOKEN_KEY);
  } catch { /* for this page only */ }
}

export const logout = () => keep(null);

export async function login(username, password) {
  if (!settings.loginUrl) throw new ApiError('NOT_SET');
  const auth = `${settings.loginUrl}/api/v1/Auth`;
  const mode = await ask(`${auth}/mode`);
  if (mode.ok && (await mode.json()).mode === 'Keycloak') throw new ApiError('SSO_ONLY');
  const response = await ask(`${auth}/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username: username.trim(), password }),
  });
  if (!response.ok) throw await problem(response);
  const answer = await response.json();
  if (answer.mustChangePassword) throw new ApiError('PASSWORD_CHANGE_REQUIRED');
  keep(answer.token);
}

async function call(path, { body, signal } = {}, again = true) {
  const response = await ask(`../api/v1/speech${path}`, {
    method: body ? 'POST' : 'GET',
    headers: { Authorization: `Bearer ${token}`, ...(body && { 'Content-Type': 'application/json' }) },
    body: body && JSON.stringify(body),
    signal,
  });
  if (response.ok) return response;
  // In the trial a new token is there for the asking (an old one, or the service was started again).
  if (response.status === 401 && settings.trialToken && again) {
    await start();
    return call(path, { body, signal }, false);
  }
  throw await problem(response);
}

export const getPresets = async () => (await call('/presets')).json();
export const getVoices = async () => (await call('/voices')).json();
export const normalize = async (body, signal) => (await call('/normalize', { body, signal })).json();

// The whole sound, with who spoke and how long it took. A connection that breaks off is an error: the rest is missing.
export async function speak(body, signal) {
  const started = performance.now();
  const response = await call('', { body, signal });
  const firstMs = performance.now() - started;
  let blob;
  try {
    blob = await response.blob();
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new ApiError('INCOMPLETE');
  }
  const header = (name) => response.headers.get(name) ?? '';
  return {
    blob,
    firstMs,
    totalMs: performance.now() - started,
    engine: header('Speech-Engine'),
    engineVoice: header('Speech-Voice'),
    notApplied: header('Speech-Not-Applied').split(',').map((name) => name.trim()).filter(Boolean),
  };
}

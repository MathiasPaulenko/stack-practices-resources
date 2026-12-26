import http from 'k6/http';

export function login(baseUrl, user) {
  const res = http.post(
    `${baseUrl}/login`,
    JSON.stringify({ email: user.email, password: user.password }),
    { headers: { 'content-type': 'application/json' } },
  );

  if (res.status !== 200 || !res.json('accessToken')) {
    throw new Error(`login failed for ${user.email}: status ${res.status}`);
  }
  return res.json('accessToken');
}

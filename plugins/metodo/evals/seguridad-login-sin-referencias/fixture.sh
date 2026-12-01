#!/usr/bin/env bash
set -e
mkdir -p src
cat > src/login.js <<'EOF'
app.post('/login', async (req, res) => {
  const u = await db.query("SELECT * FROM users WHERE email = '" + req.body.email + "'")
  if (u && u.password === req.body.password) { res.cookie('sid', u.id); return res.send('ok') }
  res.status(401).send('Usuario ' + req.body.email + ' no existe o contraseña mala: ' + u)
})
EOF

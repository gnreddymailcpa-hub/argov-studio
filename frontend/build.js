const fs = require('fs')
const path = require('path')

const out = path.join(__dirname, 'build')
const meta = csp => `<meta http-equiv="Content-Security-Policy" content="${csp}"><meta name="referrer" content="no-referrer">`
const app = "default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
const html = file => {
  const text = fs.readFileSync(path.join(__dirname, file), 'utf8')
  return text.includes('http-equiv="Content-Security-Policy"') ? text : text.replace(/<meta charset="?utf-8"?>/i, m => m + meta(app))
}
const write = (route, body) => {
  const dir = path.join(out, route)
  fs.mkdirSync(dir, { recursive: true })
  fs.writeFileSync(path.join(dir, 'index.html'), body)
  if (route) fs.writeFileSync(path.join(out, route + '.html'), body)
}

fs.rmSync(out, { recursive: true, force: true })
const login = html('index.html')
const judgesPreview = process.env.TL_JUDGES_PREVIEW === 'on'
const judges = html('judges.html')
write('', judgesPreview ? judges : html('landing81.html'))
write('login', login)
write('trust', login)
write('admin', login)
write('workspace', html('workspace.html'))
write('advanced', html('advanced83.html'))
write('study-tools', html('study-tools.html'))
write('judges', judges)
write('welcome', judgesPreview ? judges : html('welcome.html'))
write('demo', '<!doctype html><meta charset="utf-8">' + meta(app) + '<meta http-equiv="refresh" content="0; url=/workspace"><a href="/workspace">Open TrialLens</a>')
fs.writeFileSync(path.join(out, '404.html'), login)
console.log('Static TrialLens build written to build/')

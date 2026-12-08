// Generates the reproduction fixtures for
// https://github.com/tailwindlabs/tailwindcss-intellisense/issues/1636
//
// Usage:
//   node generate-fixture.js single    → ./fixture  (one project, 3000+500 generated files)
//   node generate-fixture.js worktrees  → ./fixture  (22 worktree projects, 500 files each)
//
// Then install deps inside the fixture root:
//   cd fixture && npm init -y && npm i tailwindcss@4 @tailwindcss/oxide @tailwindcss/language-server
const fs = require('fs')
const path = require('path')

const kind = process.argv[2] || 'single'
const root = path.join(__dirname, 'fixture')

function writeProject(base) {
  fs.mkdirSync(path.join(base, 'src'), { recursive: true })
  fs.mkdirSync(path.join(base, 'biggen/ignored'), { recursive: true })
  fs.writeFileSync(path.join(base, 'package.json'), JSON.stringify({ name: path.basename(base), private: true }))
  fs.writeFileSync(path.join(base, 'src/app.css'), '@import "tailwindcss";\n')
  for (let i = 0; i < 500; i++) {
    fs.writeFileSync(
      path.join(base, 'biggen/ignored/file' + i + '.html'),
      '<div class="flex p-4 text-red-500 bg-blue-200 m-' + i + '">generated fixture file ' + i + ' aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa</div>',
    )
  }
}

fs.rmSync(root, { recursive: true, force: true })

if (kind === 'worktrees') {
  for (let w = 1; w <= 22; w++) writeProject(path.join(root, 'wt' + w))
} else {
  writeProject(root)
  fs.mkdirSync(path.join(root, 'deep'), { recursive: true })
  for (let i = 0; i < 500; i++) {
    fs.writeFileSync(path.join(root, 'deep/file' + i + '.html'), '<div class="flex p-4">deep ' + i + '</div>')
  }
  // Control file: proves in scenario B that files.exclude *was* delivered:
  // picked up as a project config in scenario A, skipped in scenario B.
  fs.writeFileSync(path.join(root, 'biggen/ignored/extra.css'), '@import "tailwindcss";\n')
}

console.log('fixture written to ' + root + ' (' + kind + ')')

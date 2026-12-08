// Reads an ELK JSON graph on stdin, writes the laid-out graph on stdout.
const path = require('path');
let ELK;
try {
  ELK = require('elkjs/lib/elk.bundled.js');
} catch (e) {
  ELK = require(path.join(process.env.AZURE_ARCH_NODE_MODULES || '', 'elkjs/lib/elk.bundled.js'));
}
let input = '';
process.stdin.on('data', d => (input += d));
process.stdin.on('end', () => {
  const graph = JSON.parse(input);
  new ELK()
    .layout(graph)
    .then(r => process.stdout.write(JSON.stringify(r)))
    .catch(e => { process.stderr.write(String(e && e.stack || e)); process.exit(2); });
});

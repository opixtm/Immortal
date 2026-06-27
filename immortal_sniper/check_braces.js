const fs = require('fs');
const content = fs.readFileSync('static/omni-render.js', 'utf8');
let depth = 0;
let lines = content.split('\n');
for(let i=0; i<lines.length; i++) {
  for(let j=0; j<lines[i].length; j++) {
    if(lines[i][j] === '{') depth++;
    if(lines[i][j] === '}') {
      depth--;
      if (depth < 0) {
        console.log(`Unbalanced closing brace at line ${i+1}, char ${j+1}`);
        process.exit(1);
      }
    }
  }
}
console.log('Final depth:', depth);
if (depth > 0) console.log('Missing closing braces');

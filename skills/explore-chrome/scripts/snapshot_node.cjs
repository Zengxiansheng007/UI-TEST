function snapshotNode(line) {
  const match = /^(\s*)uid=(\S+) ([\w-]+)(?: "((?:[^"\\]|\\.)*)")?/.exec(line);
  if (!match) return null;
  return {depth:match[1].length,uid:match[2],role:match[3],
    name:match[4]?.replace(/\\(["\\])/g,'$1'),line:line.trim()};
}

module.exports = {snapshotNode};

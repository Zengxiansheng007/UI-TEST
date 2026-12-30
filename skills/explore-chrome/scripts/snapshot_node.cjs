function snapshotNode(line) {
  // MCP 1.16 omits the StaticText role. Accept only its complete quoted
  // form, never a partial label or trailing control attributes.
  const leaf = /^( *)uid=(\d+_\d+) "((?:[^"\\\r\n]|\\["\\])+)"\r?$/.exec(line);
  if (leaf) return {depth:leaf[1].length,uid:leaf[2],role:'text',
    name:leaf[3].replace(/\\(["\\])/g,'$1'),line:line.trim()};
  const match = /^(\s*)uid=(\S+) ([\w-]+)(?: "((?:[^"\\]|\\.)*)")?/.exec(line);
  if (!match) return null;
  return {depth:match[1].length,uid:match[2],role:match[3],
    name:match[4]?.replace(/\\(["\\])/g,'$1'),line:line.trim()};
}

module.exports = {snapshotNode};

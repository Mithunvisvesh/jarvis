/** Splits a reply at **bold** words: [{ text, bold }]. Everything else stays as it is. */
export function splitBold(text) {
  return String(text ?? '')
    // Not between letters or before a word, so a**2 and f(**kwargs) stay whole
    .split(/((?<![\w*])\*\*(?=[^\s*])(?:(?!\*\*)[^\n])*[^\s*]\*\*(?![\w*]))/)
    .map((part, i) => (i % 2 ? { text: part.slice(2, -2), bold: true } : { text: part, bold: false }))
    .filter(part => part.text);
}

function isTableSeparator(line) {
  const cells = splitTableRow(line)
  return cells.length > 0 && cells.every((cell) => /^:?-{3,}:?$/.test(cell.trim()))
}

function splitTableRow(line) {
  return line.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map((cell) => cell.trim())
}

function isTableStart(lines, index) {
  return lines[index]?.includes('|') && lines[index + 1]?.includes('|') && isTableSeparator(lines[index + 1])
}

function listKind(line) {
  if (/^\s*[-*+]\s+/.test(line)) return 'unordered'
  if (/^\s*\d+[.)]\s+/.test(line)) return 'ordered'
  return null
}

function renderInline(text) {
  const tokens = text.split(/(\*\*[^*]+\*\*)/g)
  return tokens.map((token, index) => token.startsWith('**') && token.endsWith('**')
    ? <strong key={index} className="font-bold text-ink">{token.slice(2, -2)}</strong>
    : <span key={index}>{token}</span>)
}

/** Render a small, text-only Markdown subset. React renders all supplied text as text nodes. */
export default function ChatMarkdown({ children }) {
  const lines = String(children ?? '').split(/\r?\n/)
  const blocks = []
  let index = 0

  while (index < lines.length) {
    if (!lines[index].trim()) {
      index += 1
      continue
    }

    if (isTableStart(lines, index)) {
      const start = index
      const header = splitTableRow(lines[index])
      const separator = splitTableRow(lines[index + 1])
      const rows = []
      index += 2
      let malformed = header.length !== separator.length
      while (index < lines.length && lines[index].includes('|') && lines[index].trim()) {
        const row = splitTableRow(lines[index])
        if (row.length !== header.length) malformed = true
        rows.push(row)
        index += 1
      }
      if (malformed) {
        const raw = lines.slice(start, index).join('\n')
        blocks.push(<p key={`plain-${start}`} className="whitespace-pre-wrap break-words">{raw}</p>)
      } else {
        blocks.push(<div key={`table-${start}`} className="max-w-full overflow-x-auto rounded-lg border border-line">
          <table className="min-w-full border-collapse text-left text-sm">
            <thead className="bg-surface-soft"><tr>{header.map((cell, cellIndex) => <th key={cellIndex} scope="col" className="border-b border-line px-3 py-2 font-bold text-ink">{renderInline(cell)}</th>)}</tr></thead>
            <tbody>{rows.map((row, rowIndex) => <tr key={rowIndex} className="border-b border-line last:border-0">{row.map((cell, cellIndex) => <td key={cellIndex} className="px-3 py-2 align-top text-muted-strong">{renderInline(cell)}</td>)}</tr>)}</tbody>
          </table>
        </div>)
      }
      continue
    }

    const kind = listKind(lines[index])
    if (kind) {
      const start = index
      const items = []
      while (index < lines.length && listKind(lines[index]) === kind) {
        items.push(lines[index].replace(/^\s*(?:[-*+]|\d+[.)])\s+/, ''))
        index += 1
      }
      const List = kind === 'ordered' ? 'ol' : 'ul'
      blocks.push(<List key={`list-${start}`} className={`${kind === 'ordered' ? 'list-decimal' : 'list-disc'} space-y-1 pl-5`}>
        {items.map((item, itemIndex) => <li key={itemIndex}>{renderInline(item)}</li>)}
      </List>)
      continue
    }

    const start = index
    const paragraph = []
    while (index < lines.length && lines[index].trim() && !isTableStart(lines, index) && !listKind(lines[index])) {
      paragraph.push(lines[index])
      index += 1
    }
    blocks.push(<p key={`paragraph-${start}`} className="whitespace-pre-wrap break-words">{renderInline(paragraph.join('\n'))}</p>)
  }

  return <div className="space-y-2">{blocks}</div>
}

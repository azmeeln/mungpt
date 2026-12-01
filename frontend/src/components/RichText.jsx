import { Fragment } from 'react'

/**
 * Minimal, safe renderer for MunGPT responses.
 * Supports **bold**, `code`, [n] citations and "- " bullet lists.
 * No HTML is injected, so model/API text can never execute markup.
 */
function renderInline(text, keyPrefix) {
  const parts = []
  const pattern = /(\*\*[^*]+\*\*|`[^`]+`|\[\d+\]|\*[^*\n]+\*)/g
  let lastIndex = 0
  let match
  let index = 0

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push(<Fragment key={`${keyPrefix}-t${index}`}>{text.slice(lastIndex, match.index)}</Fragment>)
      index += 1
    }
    const token = match[0]
    if (token.startsWith('**')) {
      parts.push(<strong key={`${keyPrefix}-b${index}`}>{token.slice(2, -2)}</strong>)
    } else if (token.startsWith('`')) {
      parts.push(<code key={`${keyPrefix}-c${index}`}>{token.slice(1, -1)}</code>)
    } else if (token.startsWith('*')) {
      parts.push(<em key={`${keyPrefix}-i${index}`}>{token.slice(1, -1)}</em>)
    } else {
      parts.push(
        <span className="cite" key={`${keyPrefix}-r${index}`}>
          {token}
        </span>,
      )
    }
    index += 1
    lastIndex = pattern.lastIndex
  }
  if (lastIndex < text.length) {
    parts.push(<Fragment key={`${keyPrefix}-end`}>{text.slice(lastIndex)}</Fragment>)
  }
  return parts
}

export function RichText({ text, className = '' }) {
  if (!text) return null
  const blocks = []
  let bullets = []

  const flush = () => {
    if (bullets.length) {
      blocks.push(
        <ul key={`ul-${blocks.length}`}>
          {bullets.map((item, i) => (
            <li key={i}>{renderInline(item, `li-${blocks.length}-${i}`)}</li>
          ))}
        </ul>,
      )
      bullets = []
    }
  }

  text.split('\n').forEach((rawLine, lineIndex) => {
    const line = rawLine.replace(/\s+$/, '')
    if (/^\s*[-*]\s+/.test(line)) {
      bullets.push(line.replace(/^\s*[-*]\s+/, ''))
      return
    }
    flush()
    if (!line.trim()) {
      blocks.push(<div key={`sp-${lineIndex}`} className="h-1.5" />)
      return
    }
    blocks.push(<p key={`p-${lineIndex}`}>{renderInline(line, `p-${lineIndex}`)}</p>)
  })
  flush()

  return <div className={`rich text-[0.9rem] leading-relaxed ${className}`}>{blocks}</div>
}

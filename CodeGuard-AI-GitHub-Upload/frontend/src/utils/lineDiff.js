/**
 * Simple LCS-based line diff between original and repaired source text.
 */
export function computeLineDiff(originalText = '', updatedText = '') {
  const oldLines = originalText.split('\n')
  const newLines = updatedText.split('\n')

  // Guard huge files with a linear fallback if needed
  if (oldLines.length * newLines.length > 250000) {
    return [
      ...oldLines.map((text, idx) => ({ type: 'removed', oldLine: idx + 1, newLine: null, text })),
      ...newLines.map((text, idx) => ({ type: 'added', oldLine: null, newLine: idx + 1, text })),
    ]
  }

  const m = oldLines.length
  const n = newLines.length
  const dp = Array.from({ length: m + 1 }, () => new Uint16Array(n + 1))

  for (let i = m - 1; i >= 0; i--) {
    for (let j = n - 1; j >= 0; j--) {
      if (oldLines[i] === newLines[j]) {
        dp[i][j] = dp[i + 1][j + 1] + 1
      } else {
        dp[i][j] = dp[i + 1][j] >= dp[i][j + 1] ? dp[i + 1][j] : dp[i][j + 1]
      }
    }
  }

  const diff = []
  let i = 0
  let j = 0
  while (i < m && j < n) {
    if (oldLines[i] === newLines[j]) {
      diff.push({ type: 'same', oldLine: i + 1, newLine: j + 1, text: oldLines[i] })
      i++
      j++
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      diff.push({ type: 'removed', oldLine: i + 1, newLine: null, text: oldLines[i] })
      i++
    } else {
      diff.push({ type: 'added', oldLine: null, newLine: j + 1, text: newLines[j] })
      j++
    }
  }

  while (i < m) {
    diff.push({ type: 'removed', oldLine: i + 1, newLine: null, text: oldLines[i] })
    i++
  }
  while (j < n) {
    diff.push({ type: 'added', oldLine: null, newLine: j + 1, text: newLines[j] })
    j++
  }

  return diff
}

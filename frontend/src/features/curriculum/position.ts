export function nextPosition(rows: { position: number }[]) {
  return rows.reduce((next, row) => Math.max(next, row.position + 1), 0);
}

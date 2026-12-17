import { test } from 'node:test'
import assert from 'node:assert/strict'
import { fmtNum, fmtPct, fmtDateTime, bogotaDateKey, dayStartISO, dayEndISO, presetRange } from './api.js'

test('fmtNum returns em dash for null', () => {
  assert.equal(fmtNum(null), '—')
})

test('fmtNum formats with es-CO grouping', () => {
  assert.equal(fmtNum(1234567), '1.234.567')
})

test('fmtPct renders negative percentage with comma decimal', () => {
  const result = fmtPct(-12.34)
  assert.ok(result.includes('-12,3'))
  assert.ok(result.includes('%'))
})

test('fmtPct returns em dash for null', () => {
  assert.equal(fmtPct(null), '—')
})

test('fmtPct returns em dash for NaN', () => {
  assert.equal(fmtPct(NaN), '—')
})

test('bogotaDateKey converts UTC instant to previous Bogota day', () => {
  assert.equal(bogotaDateKey('2026-01-01T02:00:00Z'), '2025-12-31')
})

test('bogotaDateKey returns empty string for null', () => {
  assert.equal(bogotaDateKey(null), '')
})

test('bogotaDateKey returns empty string for invalid input', () => {
  assert.equal(bogotaDateKey('invalid'), '')
})

test('fmtDateTime returns em dash for invalid date', () => {
  assert.equal(fmtDateTime('invalid'), '—')
})

test('dayStartISO builds start-of-day ISO with -05:00 offset', () => {
  assert.equal(dayStartISO('2026-02-05'), '2026-02-05T00:00:00-05:00')
})

test('dayEndISO builds end-of-day ISO with -05:00 offset', () => {
  assert.equal(dayEndISO('2026-02-05'), '2026-02-05T23:59:59-05:00')
})

const coverage = { start: '2026-02-01T06:11:20-05:00', end: '2026-02-11T15:00:00-05:00', total_points: 67141 }

test('presetRange todo returns unbounded range', () => {
  assert.deepEqual(presetRange('todo', coverage), { startISO: null, endISO: null })
})

test('presetRange ultimo returns day bounds of coverage end', () => {
  assert.deepEqual(presetRange('ultimo', coverage), {
    startISO: '2026-02-11T00:00:00-05:00',
    endISO: '2026-02-11T23:59:59-05:00',
  })
})

test('presetRange 24h ends at coverage end and starts 24h earlier', () => {
  const range = presetRange('24h', coverage)
  assert.equal(range.endISO, coverage.end)
  assert.equal(new Date(range.startISO).getTime(), new Date(coverage.end).getTime() - 24 * 3600e3)
})

test('presetRange with null coverage returns unbounded range', () => {
  assert.deepEqual(presetRange('todo', null), { startISO: null, endISO: null })
  assert.deepEqual(presetRange('ultimo', null), { startISO: null, endISO: null })
  assert.deepEqual(presetRange('24h', null), { startISO: null, endISO: null })
})

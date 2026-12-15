import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { api } from '../lib/api'
import { Button } from '../components/ui/button'
import { Badge, Card, Input } from '../components/ui/card'

const FIELDS: [string, string][] = [['salary_gross', 'Gross salary'], ['exemptions_salary', 'Salary exemptions'], ['house_property_income', 'House property income (loss negative)'], ['business_income', 'Business / professional income'], ['other_income', 'Other income'], ['tds_tcs_paid', 'TDS / TCS paid'], ['advance_tax_paid', 'Advance tax paid']]
const inr = (v: string) => '₹' + Number(v).toLocaleString('en-IN')

export default function TaxCalc() {
  const [year, setYear] = useState('2026-27'); const [v, setV] = useState<Record<string, string>>({})
  const calc = useMutation({ mutationFn: () => api('/api/tax/calculate', { body: { tax_year: year, ...Object.fromEntries(Object.entries(v).filter(([, x]) => x !== '').map(([k, x]) => [k, x])) } }) })
  const results = calc.data ? (calc.data.results ?? { [calc.data.regime]: calc.data }) : null
  return (
    <div className="space-y-4 p-6">
      <h1 className="text-xl font-semibold text-navy">Tax Calculator</h1>
      <p className="text-sm text-slate-500">Deterministic calculation from an administrator-verified configuration (no AI arithmetic).</p>
      <Card><form className="grid gap-3 sm:grid-cols-2" onSubmit={e => { e.preventDefault(); calc.mutate() }}>
        <label className="text-sm">Tax year<Input value={year} onChange={e => setYear(e.target.value)} pattern="20\d{2}-\d{2}" /></label>
        {FIELDS.map(([k, l]) => <label key={k} className="text-sm">{l}<Input type="number" step="1" min={k === 'house_property_income' ? undefined : 0} value={v[k] ?? ''} onChange={e => setV({ ...v, [k]: e.target.value })} /></label>)}
        <div className="sm:col-span-2"><Button disabled={calc.isPending}>Calculate & compare regimes</Button></div></form></Card>
      {calc.error && <p role="alert" className="rounded border border-amber-300 bg-amber-50 p-3 text-sm">{(calc.error as Error).message}</p>}
      {results && <div className="grid gap-4 lg:grid-cols-2">{Object.entries<any>(results).map(([name, r]) => (
        <Card key={name}><div className="mb-2 flex items-center justify-between"><h2 className="font-semibold capitalize text-navy">{name.replace(/_/g, ' ')}</h2>{calc.data.lower_tax_regime === name && <Badge tone="green">Lower tax</Badge>}</div>
          <table className="w-full text-sm"><tbody>{r.breakdown.map((s: any, i: number) => <tr key={i} className="border-t border-line"><td className="py-1">{s.label}<div className="text-xs text-slate-500">{s.note}</div></td><td className="text-right tabular-nums">{inr(s.amount)}</td></tr>)}</tbody></table>
          <div className="mt-3 text-sm font-semibold">Total tax: {inr(r.total_tax)} · Net payable: {inr(r.net_payable)}</div>
          {r.assumptions.length > 0 && <ul className="mt-2 list-disc pl-5 text-xs text-slate-600">{r.assumptions.map((a: string) => <li key={a}>{a}</li>)}</ul>}
          <p className="mt-2 text-xs text-slate-500">Source: {r.source_reference}</p></Card>))}</div>}
    </div>)
}

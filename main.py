from pathlib import Path
import csv, math, io
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from scipy.optimize import linprog
from pydantic import BaseModel, Field
P=Path(__file__).resolve().parent.parent/'reference'/'Day_36_FISCAL'
def read(name):
 with (P/(name+'.csv')).open(encoding='utf-8-sig') as f:
  def convert(v):
   if not v:return None
   try:return float(v)
   except ValueError:return v
  return [{k:convert(v) for k,v in r.items()} for r in csv.DictReader(f)]
A={r['parameter']:r['value'] for r in read('budget_assumptions')}; base=read('cost_drivers')
def model(s, A=A):
 ar,inv,ap,cash,ppe,debt,eq=[A[k] for k in ('opening_ar','opening_inventory','opening_ap','opening_cash','opening_ppe','opening_debt','opening_equity')]; out=[]
 annual_rev=sum(x['prior_revenue'] for x in base)*(1+A['revenue_growth'])*(1+s['revenue_change']); annual_cogs=annual_rev*(A['material_ratio']*(1+s['material_change'])+A['labour_ratio']*(1+s['labour_change'])+A['variable_oh_ratio'])+A['fixed_mfg_annual']
 for x in base:
  rev=x['prior_revenue']*(1+A['revenue_growth'])*(1+s['revenue_change']); mat=rev*A['material_ratio']*(1+s['material_change']); lab=rev*A['labour_ratio']*(1+s['labour_change']); voh=rev*A['variable_oh_ratio']; foh=A['fixed_mfg_annual']/12; cogs=mat+lab+voh+foh; op=A['opex_annual_base']*(1+A['opex_growth'])*(1+s['opex_change'])/12; dep=rev*A['depreciation_rate']; ebit=rev-cogs-op-dep; interest=A['interest_annual']/12; tax=max(0,ebit-interest)*A['tax_rate']; pat=ebit-interest-tax; nar=annual_rev*A['credit_share']*A['collection_days']/A['days_year']; ninv=annual_cogs*A['inventory_days']/A['days_year']; nap=annual_cogs*A['supplier_days']/A['days_year']; purchases=cogs+ninv-inv; matp=mat+ninv-inv; receipts=rev+ar-nar; payments=purchases+ap-nap; cfo=receipts-payments-op-tax; cap=A['capex_annual']*(1+s['capex_change'])/12; repay=A['repayment_annual']/12; borrow=A['new_borrowing']/12; closing=cash+cfo-cap-interest-repay+borrow; ppe+=cap-dep;debt+=borrow-repay;eq+=pat; gap=max(0,-closing); assets=max(0,closing)+nar+ninv+ppe; liabilities=nap+debt+gap; diff=assets-liabilities-eq
  out.append(dict(month=x['month'],revenue=rev,material=mat,labour=lab,variable_oh=voh,fixed_oh=foh,cogs=cogs,gross_profit=rev-cogs,opex=op,depreciation=dep,ebit=ebit,interest=interest,tax=tax,pat=pat,opening_ar=ar,ar=nar,opening_inventory=inv,inventory=ninv,opening_ap=ap,ap=nap,material_purchases=matp,purchases=purchases,receipts=receipts,supplier_payments=payments,cfo=cfo,capex=cap,repayments=repay,borrowing=borrow,opening_cash=cash,closing_cash=closing,ppe=ppe,debt=debt,equity=eq,funding_gap=gap,reserve_gap=max(0,A['reserve']-closing),assets=assets,liabilities=liabilities,balance_difference=diff,operating_margin=ebit/rev if rev else None))
  cash,ar,inv,ap=closing,nar,ninv,nap
 return out
class Shock(BaseModel):
 revenue_change:float=Field(0,ge=-.9,le=2)
 material_change:float=Field(0,ge=-.9,le=2)
 labour_change:float=Field(0,ge=-.9,le=2)
 opex_change:float=Field(0,ge=-.9,le=2)
 capex_change:float=Field(0,ge=-1,le=2)
 reserve:float=Field(75,ge=0,le=10000)
 new_borrowing:float=Field(0,ge=0,le=10000)
def scenario(s):
 a=dict(A,reserve=s.reserve,new_borrowing=s.new_borrowing); z=model(s.model_dump() if hasattr(s,'model_dump') else s.dict(),a); b=model(dict.fromkeys(['revenue_change','material_change','labour_change','opex_change','capex_change'],0)); sums={k:sum(x[k] for x in z) for k in ['revenue','gross_profit','opex','ebit','cfo','capex']}; return dict(**sums,operating_margin=sums['ebit']/sums['revenue'],budget_utilisation=sum(x['cogs']+x['opex']+x['depreciation'] for x in z)/sum(x['cogs']+x['opex']+x['depreciation'] for x in b),closing_cash=z[-1]['closing_cash'],peak_funding_gap=max(x['funding_gap'] for x in z),peak_reserve_gap=max(x['reserve_gap'] for x in z),max_balance_residual=max(abs(x['balance_difference']) for x in z),months=z)
def allocate(pool):
 rows=read('allocation_constraints'); sol=linprog([1-x['benefit_per_lakh'] for x in rows],A_ub=[[1]*len(rows)],b_ub=[pool],bounds=[(x['minimum'],x['maximum']) for x in rows],method='highs')
 if not sol.success:raise HTTPException(422,'Infeasible allocation: minimum commitments exceed available pool')
 return [dict(department=x['department'],allocation_lakh=float(v),gross_benefit_lakh=float(v*x['benefit_per_lakh']),net_benefit_lakh=float(v*(x['benefit_per_lakh']-1))) for x,v in zip(rows,sol.x)]
def variances():
 out=[]; flex=[]; b=scenario(Shock())['months']
 for x,y,d in zip(read('actual_performance'),b,base):
  vf=x['units_sold']/d['sales_units']; bc=y['cogs']+y['opex']+y['depreciation']; ac=x['expenditure']; fc=sum(y[k]*vf for k in ['material','labour','variable_oh'])+y['fixed_oh']+y['opex']+y['depreciation']; rv=x['revenue']-y['revenue']; cv=bc-ac
  out.append(dict(month=x['month'],revenue_variance=rv,cost_variance=cv,profit_variance=x['ebit']-y['ebit'],price_variance=x['revenue']-y['revenue']*vf,volume_variance=y['revenue']*(vf-1),material_price_variance=y['material']*vf-x['material'],material_usage_variance=0,labour_rate_variance=y['labour']*vf-x['labour'],labour_efficiency_variance=0,variable_overhead_spending=y['variable_oh']*vf-x['variable_oh'],variable_overhead_efficiency=0,fixed_overhead_spending=y['fixed_oh']-x['fixed_oh'],fixed_overhead_volume=y['fixed_oh']*(vf-1),capex_variance=y['capex']-x['capex'],budget_utilisation=ac/bc,budget_remaining=cv,budget_overspend=max(0,-cv)))
  flex.append(dict(month=x['month'],static_cost=bc,flex_cost=fc,actual_cost=ac,activity_variance=bc-fc,spending_variance=fc-ac,total_cost_variance=cv,flex_revenue=y['revenue']*vf,flex_ebit=y['revenue']*vf-fc))
 return out,flex
def validate():
 results=[]
 def compare(name,actual,expected):
  count=passed=0
  for a,e in zip(actual,expected):
   for k,v in e.items():
    if isinstance(v,(float,int)):
     count+=1;passed+=int(k in a and abs(a[k]-v)<1e-6)
  results.append(dict(check=name,passed=passed,total=count))
 compare('Master budget',scenario(Shock())['months'],read('master_budget'))
 compare('Scenario summaries',[scenario(Shock(**s)) for s in read('scenario_assumptions')],read('expected_scenario_results'))
 v,f=variances();compare('Static variances',v,read('expected_variances'));compare('Flexible budget',f,read('expected_flexible_budget'));compare('Allocation',allocate(30),read('expected_optimisation'));return results
app=FastAPI(title='FISCAL'); app.mount('/static',StaticFiles(directory=Path(__file__).parent/'static'),name='static')
@app.get('/')
def home():return FileResponse(Path(__file__).parent/'static'/'index.html')
@app.get('/api/data')
def data():
 v,f=variances();return dict(master=scenario(Shock())['months'],actual=read('actual_performance'),departments=read('departmental_budgets'),variance=v,flex=f,rolling=read('rolling_forecast'),scenarios=read('expected_scenario_results'),assumptions=read('scenario_assumptions'),allocation=allocate(30),constraints=read('allocation_constraints'),validation=validate(),sales=read('sales_budget'),production=read('production_budget'),material=read('material_budget'),labour=read('labour_budget'))
@app.post('/api/scenario')
def simulate(s:Shock):return scenario(s)
@app.get('/api/allocate')
def allocation(pool:float=30):return allocate(pool)
@app.get('/api/export')
def export():
 rows=scenario(Shock())['months']; f=io.StringIO();w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows);return StreamingResponse(iter([f.getvalue()]),media_type='text/csv',headers={'Content-Disposition':'attachment; filename=master_budget.csv'})

import csv, math, pathlib, json, calendar, statistics as st
from collections import defaultdict
from scipy.optimize import linprog
P=pathlib.Path(__file__).resolve().parent; R=pathlib.Path('/mnt/data')
def read(p):
 with open(p) as f:return list(csv.DictReader(f))
def save(name,rows):
 with open(P/(name+'.csv'),'w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def n(r,k):return float(r[k])
h=read(P/'sources/historical_cashflow.csv'); prod=read(P/'sources/product_sales.csv'); pm=read(P/'sources/product_master.csv'); annual=read(P/'sources/historical_financials.csv'); hist=[]
for i,r in enumerate(h):
 fy=int(r['month'][:4])+(int(r['month'][5:])>=4); a=next(x for x in annual if x['period']==f'FY{fy}'); rev=n(r,'revenue'); c=n(r,'cogs'); op=n(r,'wages')+n(r,'opex'); dep=n(a,'depreciation')/12
 hist.append(dict(month=r['month'],financial_year=fy,revenue=rev,cogs=c,cash_opex=op,depreciation=dep,ebit=rev-c-op-dep,capex=n(r,'capex'),cash_inflows=n(r,'inflows'),cash_outflows=n(r,'outflows'),opening_cash=n(r,'opening_cash'),closing_cash=n(r,'closing_cash'),ar=n(r,'ar'),inventory=n(r,'inventory'),ap=n(r,'ap'),interest=n(r,'interest'),tax=n(r,'tax'),budgeted_revenue=rev/([.97,1.03,1.01][i%3]),budgeted_expenditure=(c+op+dep)/([1.04,.98,1.02][i%3]),source='Day 32 monthly reconstruction; synthetic retrospective budget'))
save('historical_financials',hist)
# base calendar, product drivers use FY26 exact product mix, monthly growth rounded units with net price adjustment to preserve revenue
base=[]; sales=[]; production=[]; materials=[]; labour=[]; drivers=[]
for i,r in enumerate(hist[-12:]):
 month=f'{2026+(i>=9)}-{(i+3)%12+1:02d}'; pp=[x for x in prod if x['month']==r['month']]; rev=r['revenue']*1.08; units=0; kg=0; hrs=0; mach=0
 for p in pm:
  group=[x for x in pp if x['product_id']==p['product_id']]; oldunits=sum(n(x,'units_sold') for x in group); q=round(oldunits*1.08); pr=sum(n(x,'net_revenue_lakh') for x in group)*1.08; price=pr*100000/q; cap=n(p,'monthly_capacity_units'); k=q*n(p,'material_kg_per_unit'); l=q*n(p,'labour_hours_per_unit'); m=q*n(p,'machine_hours_per_unit'); units+=q;kg+=k;hrs+=l;mach+=m
  sales.append(dict(month=month,product_id=p['product_id'],product_category=p['product_category'],sales_units=q,net_price_inr=price,revenue_lakh=pr)); production.append(dict(month=month,product_id=p['product_id'],sales_units=q,opening_fg_units=0,desired_closing_fg_units=0,production_units=q,capacity_units=cap,utilisation=q/cap));
 base.append(dict(month=month,prior_revenue=r['revenue'],sales_units=units,material_kg=kg,labour_hours=hrs,machine_hours=mach))
save('sales_budget',sales);save('production_budget',production);save('cost_drivers',base)
# assumptions use FY26 cost behavior Day33, growth 8% variable cogs, fixed factory overhead constant vs Day32 proportional COGS => documented
A={'revenue_growth':.08,'material_rate_change':0,'labour_rate_change':0,'fixed_mfg_annual':326,'opex_growth':.06,'depreciation_rate':1/30,'interest_annual':60,'tax_rate':.25,'capex_annual':100,'repayment_annual':60,'reserve':75,'credit_share':.8,'collection_days':65,'inventory_days':95,'supplier_days':50,'new_borrowing':0,'material_ratio':717.2/2400,'labour_ratio':391.2/2400,'variable_oh_ratio':195.6/2400,'opex_annual_base':480,'opening_cash':34,'opening_ar':380,'opening_inventory':460,'opening_ap':250,'opening_ppe':870,'opening_debt':650,'opening_equity':844,'days_year':365}
save('budget_assumptions',[dict(parameter=k,value=v,source='Day 31–34 baseline or documented FY2027 assumption') for k,v in A.items()]);
scens=[('Base',0,0,0,0,0),('Revenue growth',.10,0,0,0,0),('Revenue decline',-.10,0,0,0,0),('Material inflation',0,.10,0,0,0),('Labour inflation',0,0,.10,0,0),('Marketing expansion',0,0,0,.05,0),('Operating cost reduction',0,0,0,-.10,0),('Capex deferral',0,0,0,0,-.50),('Departmental reduction',0,0,0,-.05,0),('Combined adverse',-.20,.15,.10,.10,0)]
sc=[dict(scenario=s,revenue_change=v,material_change=m,labour_change=l,opex_change=o,capex_change=c) for s,v,m,l,o,c in scens];save('scenario_assumptions',sc)
def model(s):
 ar,inv,ap,cash,ppe,debt,eq=[A[k] for k in ('opening_ar','opening_inventory','opening_ap','opening_cash','opening_ppe','opening_debt','opening_equity')]; out=[]
 annual_rev=sum(x['prior_revenue'] for x in base)*(1+A['revenue_growth'])*(1+s['revenue_change']); annual_cogs=annual_rev*(A['material_ratio']*(1+s['material_change'])+A['labour_ratio']*(1+s['labour_change'])+A['variable_oh_ratio'])+A['fixed_mfg_annual']
 for x in base:
  rev=x['prior_revenue']*(1+A['revenue_growth'])*(1+s['revenue_change']); mat=rev*A['material_ratio']*(1+s['material_change']); lab=rev*A['labour_ratio']*(1+s['labour_change']); voh=rev*A['variable_oh_ratio']; foh=A['fixed_mfg_annual']/12; cogs=mat+lab+voh+foh; op=A['opex_annual_base']*(1+A['opex_growth'])*(1+s['opex_change'])/12; dep=rev*A['depreciation_rate']; ebit=rev-cogs-op-dep; interest=A['interest_annual']/12; tax=max(0,ebit-interest)*A['tax_rate']; pat=ebit-interest-tax; nar=annual_rev*A['credit_share']*A['collection_days']/A['days_year']; ninv=annual_cogs*A['inventory_days']/A['days_year']; nap=annual_cogs*A['supplier_days']/A['days_year']; purchases=cogs+ninv-inv; matp=mat+ninv-inv; receipts=rev+ar-nar; payments=purchases+ap-nap; cfo=receipts-payments-op-tax; cap=A['capex_annual']*(1+s['capex_change'])/12; repay=A['repayment_annual']/12; borrow=A['new_borrowing']/12; closing=cash+cfo-cap-interest-repay+borrow; ppe+=cap-dep;debt+=borrow-repay;eq+=pat; gap=max(0,-closing); assets=max(0,closing)+nar+ninv+ppe; liabilities=nap+debt+gap; diff=assets-liabilities-eq
  out.append(dict(month=x['month'],revenue=rev,material=mat,labour=lab,variable_oh=voh,fixed_oh=foh,cogs=cogs,gross_profit=rev-cogs,opex=op,depreciation=dep,ebit=ebit,interest=interest,tax=tax,pat=pat,opening_ar=ar,ar=nar,opening_inventory=inv,inventory=ninv,opening_ap=ap,ap=nap,material_purchases=matp,purchases=purchases,receipts=receipts,supplier_payments=payments,cfo=cfo,capex=cap,repayments=repay,borrowing=borrow,opening_cash=cash,closing_cash=closing,ppe=ppe,debt=debt,equity=eq,funding_gap=gap,reserve_gap=max(0,A['reserve']-closing),assets=assets,liabilities=liabilities,balance_difference=diff,operating_margin=ebit/rev if rev else None))
  cash,ar,inv,ap=closing,nar,ninv,nap
 return out
b=model(sc[0]);save('master_budget',b)
for x,y in zip(base,b):
 materials.append(dict(month=x['month'],material_kg_used=x['material_kg'],standard_price_inr_per_kg=y['material']*100000/x['material_kg'],usage_cost_lakh=y['material'],opening_rm_value_lakh=y['opening_inventory'],closing_rm_value_lakh=y['inventory'],purchases_cost_lakh=y['material_purchases']))
 labour.append(dict(month=x['month'],standard_hours=x['labour_hours'],rate_inr_per_hour=y['labour']*100000/x['labour_hours'],labour_cost_lakh=y['labour']))
save('material_budget',materials);save('labour_budget',labour)
# departmental ledger mutually exclusive, separate synthetic FY27 actuals first 6 months; volume and price factors
D=['Manufacturing','Sales and Marketing','Finance and Administration','Human Resources','Technology','Procurement and Logistics']; shares=[0,.30,.30,.15,.10,.15]; dept=[]; actual=[]; variances=[]; flex=[]
for i,(x,y) in enumerate(zip(base,b)):
 q=x['sales_units']; aq=round(q*[.96,1.02,.94,1.04,.95,1.01][i%6]); vf=aq/q; pf=.99; apx=y['revenue']*vf*pf; am=y['material']*vf*1.06; al=y['labour']*vf*1.03; av=y['variable_oh']*vf*1.02; af=y['fixed_oh']*1.01; ao=y['opex']*1.04; ad=y['depreciation']; ae=apx-am-al-av-af-ao-ad; fc=y['material']*vf+y['labour']*vf+y['variable_oh']*vf+y['fixed_oh']+y['opex']+ad; ac=am+al+av+af+ao+ad; bc=y['cogs']+y['opex']+ad
 if i<6:
  actual.append(dict(month=x['month'],units_sold=aq,units_produced=aq,net_price_inr=apx*100000/aq,revenue=apx,material=am,labour=al,variable_oh=av,fixed_oh=af,opex=ao,depreciation=ad,ebit=ae,expenditure=ac,capex=y['capex']*1.1,actual_status='simulated'))
  variances.append(dict(month=x['month'],revenue_variance=apx-y['revenue'],cost_variance=bc-ac,profit_variance=ae-y['ebit'],price_variance=apx-y['revenue']*vf,volume_variance=y['revenue']*(vf-1),material_price_variance=y['material']*vf-am,material_usage_variance=0,labour_rate_variance=y['labour']*vf-al,labour_efficiency_variance=0,variable_overhead_spending=y['variable_oh']*vf-av,variable_overhead_efficiency=0,fixed_overhead_spending=y['fixed_oh']-af,fixed_overhead_volume=y['fixed_oh']*(vf-1),capex_variance=y['capex']-y['capex']*1.1,budget_utilisation=ac/bc,budget_remaining=bc-ac,budget_overspend=max(0,ac-bc)))
  flex.append(dict(month=x['month'],static_cost=bc,flex_cost=fc,actual_cost=ac,activity_variance=bc-fc,spending_variance=fc-ac,total_cost_variance=bc-ac,flex_revenue=y['revenue']*vf,flex_ebit=y['revenue']*vf-fc))
 for j,d in enumerate(D):
  cost=y['cogs']+ad if j==0 else y['opex']*shares[j]; act=(am+al+av+af+ad if j==0 else y['opex']*shares[j]*[0,1.10,1.02,.95,1.15,1.0][j]) if i<6 else None
  # weighted multipliers normalized to reconcile actual opex
  if i<6 and j>0:act=ao*shares[j]*[0,1.10,1.02,.95,1.15,1.0][j]/sum(shares[k]*[0,1.10,1.02,.95,1.15,1.0][k] for k in range(6))
  dept.append(dict(month=x['month'],department=d,cost_centre=f'CC{j+1}',budget_expenditure=cost,actual_expenditure=act,variance=cost-act if act is not None else None,utilisation=act/cost if act is not None else None))
save('departmental_budgets',dept);save('actual_performance',actual);save('expected_variances',variances);save('expected_flexible_budget',flex)
# historical departmental budget ledger, product historical detail separately preserving Day33 source
hd=[]
for r in hist:
 for j,d in enumerate(D):
  ac=r['cogs']+r['depreciation'] if j==0 else r['cash_opex']*shares[j]; hd.append(dict(month=r['month'],financial_year=r['financial_year'],department=d,cost_centre=f'CC{j+1}',expense_category='manufacturing and depreciation' if j==0 else 'cash operating expenses',actual_expenditure=ac,budgeted_expenditure=ac*r['budgeted_expenditure']/(r['cogs']+r['cash_opex']+r['depreciation']),actual_revenue=r['revenue'] if j==1 else 0,budgeted_revenue=r['budgeted_revenue'] if j==1 else 0))
save('historical_departmental',hd);save('source_margin_product_sales',prod)
# rolling as of Sep 2026: Oct–Sep 12 future months + 6 completed FY27 simulated actuals; forecast baselines frozen
rolling=[]; known=[r['revenue'] for r in hist]+[r['revenue'] for r in actual]; avg=st.mean(known); moving=st.mean(known[-3:]); factor=sum(r['revenue'] for r in actual)/sum(r['revenue'] for r in b[:6]);
for i in range(18):
 if i<6: month=b[i]['month']; status='simulated actual'; val=actual[i]['revenue']; budget=b[i]['revenue']; seasonal=None; av=None; ma=None
 else:
  month=f'{2026+(i+3)//12}-{(i+3)%12+1:02d}'; status='forecast'; budget=b[i%12]['revenue']*(1 if i<12 else 1.06); val=budget*factor; seasonal=known[-12+(i-6)]; av=avg; ma=moving
 rolling.append(dict(month=month,status=status,original_budget=budget,driver_revenue=val,historical_average=av,moving_average_3=ma,seasonal_naive=seasonal))
save('rolling_forecast',rolling)
# optimisation continuous allocation in lakh, reserve-backed discretionary 30L, mandatory separate illustrative
alloc=[dict(department=d,minimum=mn,maximum=mx,benefit_per_lakh=ret,mandatory=mandatory) for d,mn,mx,ret,mandatory in zip(D,[3,2,1,1,1,2],[10,9,4,4,6,8],[1.5,1.4,.8,.9,1.3,1.6],[40,15,12,8,5,10])];save('allocation_constraints',alloc)
sol=linprog([-x['benefit_per_lakh'] for x in alloc],A_ub=[[1]*6],b_ub=[30],bounds=[(x['minimum'],x['maximum']) for x in alloc],method='highs');assert sol.success
opt=[dict(department=x['department'],allocation_lakh=float(v),gross_benefit_lakh=float(v*x['benefit_per_lakh']),net_benefit_lakh=float(v*(x['benefit_per_lakh']-1))) for x,v in zip(alloc,sol.x)];save('expected_optimisation',opt)
ss=[]
for s in sc:
 z=model(s); sums={k:sum(x[k] for x in z) for k in ['revenue','gross_profit','opex','ebit','cfo','capex']};ss.append(dict(scenario=s['scenario'],**sums,operating_margin=sums['ebit']/sums['revenue'],budget_utilisation=sum(x['cogs']+x['opex']+x['depreciation'] for x in z)/sum(x['cogs']+x['opex']+x['depreciation'] for x in b),closing_cash=z[-1]['closing_cash'],peak_funding_gap=max(x['funding_gap'] for x in z),peak_reserve_gap=max(x['reserve_gap'] for x in z),max_balance_residual=max(abs(x['balance_difference']) for x in z)))
save('expected_scenario_results',ss)
#  validation reference values
cases=[]
def test(name,inputs,formula,result,tol=1e-6):cases.append(dict(id=f'F{len(cases)+1:02}',test=name,inputs=inputs,formula=formula,expected=result,tolerance=tol,actual_application='',status='Pending'))
y=b[0];x=base[0];v=variances[0];f=flex[0]
for k in ['revenue','material','labour','variable_oh','fixed_oh','cogs','gross_profit','opex','depreciation','ebit','tax','pat','material_purchases','receipts','supplier_payments','cfo','closing_cash','assets','liabilities','equity','balance_difference','reserve_gap'] :test('April '+k,'Base April FY27','master_budget.csv '+k,y[k])
for k in ['revenue_variance','cost_variance','profit_variance','price_variance','volume_variance','material_price_variance','labour_rate_variance','budget_utilisation','budget_overspend']:test('April '+k,'Simulated April','expected_variances.csv '+k,v[k])
for k in ['flex_cost','activity_variance','spending_variance']:test('April '+k,'Simulated April','expected_flexible_budget.csv '+k,f[k])
for name,inp,formula,res in [('Production','sales=100 opening=5 closing=10','100+10-5',105),('Zero budget','actual=5 budget=0','utilisation undefined','N/M'),('Negative budget','budget=-1','reject negative expense budget','Reject'),('Missing data','revenue blank','reject','Reject'),('MAE','actual=[10,20], forecast=[8,23]','(2+3)/2',2.5),('RMSE','errors=[2,-3]','sqrt(6.5)',math.sqrt(6.5)),('WAPE','actual sum=30 abs errors=5','5/30',1/6),('Bias','errors actual minus forecast=[2,-3]','mean',-.5),('Allocation sum','six departments','sum allocation',sum(sol.x)),('Allocation benefit','six departments','sum gross benefit',-sol.fun),('Infeasible allocation','available=5 minimum sum=10','reject','Infeasible'),('Scenario adverse','combined adverse','max reserve gap',ss[-1]['peak_reserve_gap'])]:test(name,inp,formula,res)
save('validation_cases',cases)
# historical annual check
for a in annual:
 z=[r for r in hist if r['financial_year']==int(a['period'][2:])];assert all(abs(sum(x[k] for x in z)-n(a,k2))<1e-7 for k,k2 in [('revenue','revenue'),('cogs','cogs'),('cash_opex','opex'),('depreciation','depreciation'),('ebit','ebit')]);assert abs(z[-1]['closing_cash']-n(a,'cash'))<1e-7
assert max(abs(x['balance_difference']) for s in sc for x in model(s))<1e-7
assert all(x['production_units']<=x['capacity_units'] for x in production), 'capacity exceeded'
print(json.dumps({'base':ss[0],'adverse':ss[-1],'opt':opt,'actual_profit':sum(x['ebit'] for x in actual),'budget_profit':sum(x['ebit'] for x in b[:6]),'cases':len(cases)},indent=2))

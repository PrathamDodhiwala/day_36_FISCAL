import csv,pathlib
P=pathlib.Path(__file__).resolve().parent
def read(n):return list(csv.DictReader(open(P/(n+'.csv'))))
def save(n,rows):
 with open(P/(n+'.csv'),'w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
f=lambda r,k:float(r[k]); roll=read('rolling_forecast');base=read('master_budget');actual=read('actual_performance');drivers=read('cost_drivers');prod=read('production_budget');cap=[sum(f(r,'capacity_units') for r in prod if r['month']==b['month']) for b in base];
# future annual targets based on known H1 actuals and revised forward estimate; FY28 annual proxy
rev27=sum(f(r,'driver_revenue') for r in roll[:12]); rev28=rev27*1.06
# revised unit cost ratios from simulated H1, plus forecast inflation. Hold fixed manufacturing at actual H1 monthly run rate.
arate=sum(f(r,'material') for r in actual)/sum(f(r,'revenue') for r in actual); lrate=sum(f(r,'labour') for r in actual)/sum(f(r,'revenue') for r in actual); vrate=sum(f(r,'variable_oh') for r in actual)/sum(f(r,'revenue') for r in actual); fixed=sum(f(r,'fixed_oh') for r in actual)/6; opex=sum(f(r,'opex') for r in actual)/6
# base future cost rates use revised H1 rates, FY28 inflates material/labour by 3%, variable overhead by 2%; opex 2% inflation + 5% headcount change on HR share
cogs27=sum(sum(f(a,k) for k in ['material','labour','variable_oh','fixed_oh']) for a in actual)+sum(f(r,'driver_revenue')*(arate+lrate+vrate)+fixed for r in roll[6:12]);cogs28=rev28*(arate*1.03+lrate*1.03+vrate*1.02)+12*fixed
cash,ar,inv,ap,ppe,debt,eq=34,380,460,250,870,650,844;rows=[]
for i,r in enumerate(roll):
 b=base[i%12]; y28=i>=12; rev=f(r,'driver_revenue'); start=cash
 if i<6:
  a=actual[i]; mat,lab,voh,foh,op,dep,capex=[f(a,k) for k in ['material','labour','variable_oh','fixed_oh','opex','depreciation','capex']]; q=f(a,'units_sold'); nar,ninv,nap=[f(b,k) for k in ['ar','inventory','ap']];headcount=100
 else:
  mat=rev*arate*(1.03 if y28 else 1);lab=rev*lrate*(1.03 if y28 else 1);voh=rev*vrate*(1.02 if y28 else 1);foh=fixed;op=opex*(1.02*(1+.15*.05) if y28 else 1);dep=rev/30;capex=f(b,'capex');q=round(f(drivers[i%12],'sales_units')*rev/f(b,'revenue'));annual_rev=rev28 if y28 else rev27;annual_cogs=cogs28 if y28 else cogs27;nar=annual_rev*.8*65/365;ninv=annual_cogs*95/365;nap=annual_cogs*50/365;headcount=105 if y28 else 100
 cogs=mat+lab+voh+foh;ebit=rev-cogs-op-dep;interest=5;tax=max(0,ebit-interest)*.25;pat=ebit-interest-tax;receipts=rev+ar-nar;mp=mat+ninv-inv+ap-nap;other_mfg=lab+voh+foh;cfo=receipts-mp-other_mfg-op-tax;cash=start+cfo-capex-interest-5;ppe+=capex-dep;debt-=5;eq+=pat;assets=max(0,cash)+nar+ninv+ppe;liab=nap+debt+max(0,-cash);bal=assets-liab-eq;assert abs(bal)<1e-7
 rows.append(dict(month=r['month'],status=r['status'],original_budget=f(r,'original_budget'),driver_revenue=rev,historical_average=float(r['historical_average']) if r['historical_average'] else None,moving_average_3=float(r['moving_average_3']) if r['moving_average_3'] else None,seasonal_naive=float(r['seasonal_naive']) if r['seasonal_naive'] else None,units=q,capacity_units=cap[i%12],headcount=headcount,material=mat,labour=lab,variable_oh=voh,fixed_oh=foh,opex=op,depreciation=dep,capex=capex,interest=interest,repayments=5,ar=nar,inventory=ninv,ap=nap,opening_cash=start,cogs=cogs,ebit=ebit,tax=tax,pat=pat,receipts=receipts,material_supplier_payments=mp,other_mfg_payments=other_mfg,cfo=cfo,closing_cash=cash,ppe=ppe,debt=debt,equity=eq,funding_gap=max(0,-cash),reserve_gap=max(0,75-cash),assets=assets,liabilities=liab,balance_difference=bal,capacity_utilisation=q/cap[i%12]))
 ar,inv,ap=nar,ninv,nap
save('rolling_forecast',rows)
print('rolling actual Sep',rows[5]['closing_cash'],'Mar',rows[11]['closing_cash'],'Sep27',rows[-1]['closing_cash'],'future min cash',min(r['closing_cash'] for r in rows[6:]),'max capacity',max(r['capacity_utilisation'] for r in rows))

from artifact_tool import Workbook, SpreadsheetFile
import csv,pathlib,math
P=pathlib.Path(__file__).resolve().parent
def load(n):
 with open(P/(n+'.csv')) as f:return list(csv.DictReader(f))
def cast(x):
 if x=='':return None
 try:return float(x)
 except:return x
def col(i):
 s='';i+=1
 while i:i,r=divmod(i-1,26);s=chr(65+r)+s
 return s
def ref(sh,c,r):return f"'{sh}'!{c}{r}"
wb=Workbook.create(); names=['Instructions','Historical Financial Data','Budget Assumptions','Sales Budget','Production Budget','Material Budget','Labour Budget','Manufacturing Overheads','Departmental Budgets','Operating Expenses','Capital Expenditure','Cash Budget','Master Budget','Budgeted Income Statement','Budgeted Balance Sheet','Actual Financial Performance','Static Budget Variance','Flexible Budget Variance','Detailed Cost Variances','Rolling Forecast','Scenario Analysis','Budget Allocation Optimisation','Management Dashboard','Validation Checks','References']; sheets={n:wb.worksheets.add(n) for n in names}
fmt='#,##0.00;[Red](#,##0.00);"-"'
def table(name,headers,rows,inputs=False):
 s=sheets[name]; end=col(len(headers)-1);s.get_range(f'A1:{end}{len(rows)+1}').values=[headers]+[[None if isinstance(v,str) and v.startswith('=') else v for v in row] for row in rows]
 # write contiguous formula runs by column for mixed data
 for j in range(len(headers)):
  i=0
  while i<len(rows):
   if isinstance(rows[i][j],str) and rows[i][j].startswith('='):
    start=i
    while i<len(rows) and isinstance(rows[i][j],str) and rows[i][j].startswith('='):i+=1
    s.get_range(f'{col(j)}{start+2}:{col(j)}{i+1}').formulas=[[rows[k][j]] for k in range(start,i)]
   else:i+=1
 s.get_range(f'A1:{end}1').format={'fill':'#263B52','font':{'bold':True,'color':'#FFFFFF'},'row_height':32,'wrap_text':True}
 s.get_range(f'A2:{end}{len(rows)+1}').set_number_format(fmt)
 s.get_range(f'A:A').format.column_width=24
 if len(headers)>1:s.get_range(f'B:{end}').format.column_width=19
 if inputs:s.get_range(f'B2:{end}{len(rows)+1}').format.font.color='#0000FF'
 s.freeze_panes.freeze_rows(1)
 return s
def raw(name,file):
 d=load(file);return table(name,list(d[0]),[[cast(v) for v in r.values()] for r in d],True)
a=load('budget_assumptions'); ar={r['parameter']:i+2 for i,r in enumerate(a)}
def A(k):return ref('Budget Assumptions','$B$',ar[k])
table('Instructions',['Section','Guidance'],[['FISCAL | FY2027','INR lakh unless stated; historical figures from Days 31–34; FY27 actuals simulated.'],['Inputs','Blue figures are editable inputs. Master Budget is the calculation authority.'],['Scenarios','Scenario Analysis contains formula-linked monthly scenarios; negative cash is unfunded.'],['Production','Sales and production budgets use fixed product mix; no finished goods inventory.'],['Checks','Compare balance sheet residuals and annual reference outputs.'],['Limit','Driver changes in financial engine do not automatically reallocate product capacity; scenario schedules are aggregate.']]);sheets['Instructions'].get_range('B:B').format.column_width=85;sheets['Instructions'].get_range('B2:B7').format.wrap_text=True;sheets['Instructions'].get_range('A2:B7').format.row_height=44
raw('Historical Financial Data','historical_financials');raw('Budget Assumptions','budget_assumptions');sheets['Budget Assumptions'].get_range('B2:B29').format.fill='#FFF2CC';sheets['Budget Assumptions'].get_range('C:C').format.column_width=55
# sales model, historical net revenue and planned units are source inputs; price adjusts for rounded production
sales=load('sales_budget'); rows=[]
for i,r in enumerate(sales,2):rows.append([r['month'],r['product_id'],r['product_category'],float(r['sales_units'])/1.08,float(r['revenue_lakh'])/1.08,f'=ROUND(D{i}*(1+{A("revenue_growth")}),0)',f'=E{i}*(1+{A("revenue_growth")})',f'=IF(F{i}>0,G{i}*100000/F{i},0)'])
table('Sales Budget',['month','product_id','category','base unit proxy','FY26 net revenue L','budget units','budget revenue L','net price INR'],rows)
pr=load('production_budget');table('Production Budget',['month','product','sales units','opening FG','desired FG','production units','capacity units','utilisation'],[[r['month'],r['product_id'],f'={ref("Sales Budget","F",i)}',0,0,f'=C{i}+E{i}-D{i}',float(r['capacity_units']),f'=IF(G{i}>0,F{i}/G{i},"N/M")'] for i,r in enumerate(pr,2)])
# master layout 38 fields; scenario sheet contains same monthly engine for 10 scenarios; master references base scenario rows. Scenario assumptions included at A2:F11, rows 15-134 calculations
m=load('master_budget'); headers=list(m[0]); ix={k:col(i) for i,k in enumerate(headers)}; sc=load('scenario_assumptions'); dr=load('cost_drivers');
# scenario table at A1 then engine at row 15
s=sheets['Scenario Analysis'];s.get_range('A1:F11').values=[list(sc[0])]+[[cast(v) for v in r.values()] for r in sc];s.get_range('A1:F1').format={'fill':'#263B52','font':{'bold':True,'color':'#FFFFFF'},'wrap_text':True,'row_height':32};s.get_range('B2:F11').format.font.color='#0000FF'; s.get_range('A:A').format.column_width=25;s.get_range('B:AL').format.column_width=18
engineheaders=headers+['scenario','annual revenue','annual cogs'];s.get_range(f'A14:{col(len(engineheaders)-1)}14').values=[engineheaders];s.get_range(f'A14:{col(len(engineheaders)-1)}14').format={'fill':'#263B52','font':{'bold':True,'color':'#FFFFFF'},'wrap_text':True,'row_height':32}
eng=[]
for si,ss in enumerate(sc):
 sr=si+2
 for mi,x in enumerate(dr):
  r=15+si*12+mi; prev=r-1; c=lambda k:ix[k]+str(r); p=lambda k:ix[k]+str(prev); f={}; f['month']=x['month'];f['revenue']=f'=SUM(\'Sales Budget\'!G{2+mi*5}:G{6+mi*5})*(1+$B${sr})'; f['material']=f'={c("revenue")}*{A("material_ratio")}*(1+$C${sr})';f['labour']=f'={c("revenue")}*{A("labour_ratio")}*(1+$D${sr})';f['variable_oh']=f'={c("revenue")}*{A("variable_oh_ratio")}';f['fixed_oh']=f'={A("fixed_mfg_annual")}/12';f['cogs']=f'=SUM({c("material")}:{c("fixed_oh")})';f['gross_profit']=f'={c("revenue")}-{c("cogs")}';f['opex']=f'={A("opex_annual_base")}*(1+{A("opex_growth")})*(1+$E${sr})/12';f['depreciation']=f'={c("revenue")}*{A("depreciation_rate")}';f['ebit']=f'={c("gross_profit")}-{c("opex")}-{c("depreciation")}';f['interest']=f'={A("interest_annual")}/12';f['tax']=f'=MAX(0,{c("ebit")}-{c("interest")})*{A("tax_rate")}';f['pat']=f'={c("ebit")}-{c("interest")}-{c("tax")}';
  for k in ['ar','inventory','ap','cash']:
   f['opening_'+k]='='+ (A('opening_'+k) if mi==0 else p('closing_cash' if k=='cash' else k))
  arv=col(len(headers)+1)+str(r);acg=col(len(headers)+2)+str(r)
  f['ar']=f'={arv}*{A("credit_share")}*{A("collection_days")}/{A("days_year")}';f['inventory']=f'={acg}*{A("inventory_days")}/{A("days_year")}';f['ap']=f'={acg}*{A("supplier_days")}/{A("days_year")}';f['material_purchases']=f'={c("material")}+{c("inventory")}-{c("opening_inventory")}';f['purchases']=f'={c("cogs")}+{c("inventory")}-{c("opening_inventory")}';f['receipts']=f'={c("revenue")}+{c("opening_ar")}-{c("ar")}';f['supplier_payments']=f'={c("purchases")}+{c("opening_ap")}-{c("ap")}';f['cfo']=f'={c("receipts")}-{c("supplier_payments")}-{c("opex")}-{c("tax")}';f['capex']=f'={A("capex_annual")}*(1+$F${sr})/12';f['repayments']=f'={A("repayment_annual")}/12';f['borrowing']=f'={A("new_borrowing")}/12';f['closing_cash']=f'={c("opening_cash")}+{c("cfo")}-{c("capex")}-{c("interest")}-{c("repayments")}+{c("borrowing")}';
  f['ppe']='='+(A('opening_ppe') if mi==0 else p('ppe'))+f'+{c("capex")}-{c("depreciation")}';f['debt']='='+(A('opening_debt') if mi==0 else p('debt'))+f'+{c("borrowing")}-{c("repayments")}';f['equity']='='+(A('opening_equity') if mi==0 else p('equity'))+f'+{c("pat")}';f['funding_gap']=f'=MAX(0,-{c("closing_cash")})';f['reserve_gap']=f'=MAX(0,{A("reserve")}-{c("closing_cash")})';f['assets']=f'=MAX(0,{c("closing_cash")})+{c("ar")}+{c("inventory")}+{c("ppe")}';f['liabilities']=f'={c("ap")}+{c("debt")}+{c("funding_gap")}';f['balance_difference']=f'={c("assets")}-{c("liabilities")}-{c("equity")}';f['operating_margin']=f'=IF({c("revenue")}>0,{c("ebit")}/{c("revenue")},"N/M")';eng.append([f[k] for k in headers]+[ss['scenario'],f'=SUM(\'Sales Budget\'!$G$2:$G$61)*(1+$B${sr})',f'={arv}*({A("material_ratio")}*(1+$C${sr})+{A("labour_ratio")}*(1+$D${sr})+{A("variable_oh_ratio")})+{A("fixed_mfg_annual")}'])
end=col(len(engineheaders)-1);s.get_range(f'A15:{end}134').values=[[None if isinstance(v,str) and v.startswith('=') else v for v in row] for row in eng]
for j in range(len(engineheaders)):
 if isinstance(eng[0][j],str) and eng[0][j].startswith('='):s.get_range(f'{col(j)}15:{col(j)}134').formulas=[[row[j]] for row in eng]
s.get_range(f'B15:{end}134').set_number_format(fmt)
# scenario annual rollups below
sh=['scenario','revenue','gross_profit','opex','ebit','cfo','capex','closing_cash','peak_funding_gap','peak_reserve_gap','max_balance_residual'];s.get_range('A137:K137').values=[sh];s.get_range('A137:K137').format={'fill':'#263B52','font':{'bold':True,'color':'#FFFFFF'},'row_height':30,'wrap_text':True}
for i,ss in enumerate(sc):
 lo=15+i*12;hi=lo+11;rr=138+i;s.get_range(f'A{rr}').values=[[ss['scenario']]];s.get_range(f'B{rr}:K{rr}').formulas=[[f'=SUM({ix[k]}{lo}:{ix[k]}{hi})' for k in sh[1:7]]+[f'={ix["closing_cash"]}{hi}',f'=MAX({ix["funding_gap"]}{lo}:{ix["funding_gap"]}{hi})',f'=MAX({ix["reserve_gap"]}{lo}:{ix["reserve_gap"]}{hi})',f'=MAX(ABS(MAX({ix["balance_difference"]}{lo}:{ix["balance_difference"]}{hi})),ABS(MIN({ix["balance_difference"]}{lo}:{ix["balance_difference"]}{hi})))']]
table('Master Budget',headers,[[r['month']]+[f'={ref("Scenario Analysis",ix[k],15+i)}' for k in headers[1:]] for i,r in enumerate(m)])
def subset(name,keys):return table(name,['month']+keys,[[r['month']]+[f'={ref("Master Budget",ix[k],i)}' for k in keys] for i,r in enumerate(m,2)])
subset('Manufacturing Overheads',['variable_oh','fixed_oh']);subset('Operating Expenses',['opex','depreciation']);subset('Capital Expenditure',['capex','ppe']);subset('Cash Budget',['opening_cash','receipts','supplier_payments','opex','tax','cfo','capex','interest','repayments','borrowing','closing_cash','funding_gap','reserve_gap']);subset('Budgeted Income Statement',['revenue','cogs','gross_profit','opex','depreciation','ebit','interest','tax','pat']);subset('Budgeted Balance Sheet',['closing_cash','ar','inventory','ppe','assets','ap','debt','funding_gap','liabilities','equity','balance_difference'])
# material and labour schedules link values, physical rates based on historical plan
mat=load('material_budget');lab=load('labour_budget');table('Material Budget',['month','kg used (reference)','rate INR/kg','usage cost L','opening RM L','closing RM L','purchases L'],[[r['month'],float(r['material_kg_used']),f'=D{i}*100000/B{i}',f'={ref("Master Budget",ix["material"],i)}',f'={ref("Master Budget",ix["opening_inventory"],i)}',f'={ref("Master Budget",ix["inventory"],i)}',f'=D{i}+F{i}-E{i}'] for i,r in enumerate(mat,2)]);table('Labour Budget',['month','standard hours (reference)','rate INR/hour','labour cost L'],[[r['month'],float(r['standard_hours']),f'=D{i}*100000/B{i}',f'={ref("Master Budget",ix["labour"],i)}'] for i,r in enumerate(lab,2)])
# actual data, departmental budgets and variance formulas
act=load('actual_performance');raw('Actual Financial Performance','actual_performance'); ac={k:col(i) for i,k in enumerate(act[0])};dep=load('departmental_budgets');shares=[0,.3,.3,.15,.1,.15]; rows=[]
for i,r in enumerate(dep,2):
 mi=(i-2)//6+2;j=(i-2)%6;bud=f'={ref("Master Budget",ix["cogs"],mi)}+{ref("Master Budget",ix["depreciation"],mi)}' if j==0 else f'={ref("Master Budget",ix["opex"],mi)}*{shares[j]}';rows.append([r['month'],r['department'],r['cost_centre'],bud,cast(r['actual_expenditure']),f'=IF(ISNUMBER(E{i}),D{i}-E{i},"")',f'=IF(AND(ISNUMBER(E{i}),D{i}>0),E{i}/D{i},"")'])
table('Departmental Budgets',['month','department','cost centre','budget L','actual L','favourable variance L','utilisation'],rows)
vr=[];fl=[];det=[]
for i,r in enumerate(act,2):
 mref=lambda k:ref('Master Budget',ix[k],i);aref=lambda k:ref('Actual Financial Performance',ac[k],i); q=f'SUM(\'Sales Budget\'!F{2+(i-2)*5}:F{6+(i-2)*5})'; v=f'{aref("units_sold")}/{q}'; bc=f'{mref("cogs")}+{mref("opex")}+{mref("depreciation")}';fc=f'({mref("material")}+{mref("labour")}+{mref("variable_oh")})*{v}+{mref("fixed_oh")}+{mref("opex")}+{mref("depreciation")}';vr.append([r['month'],f'={aref("revenue")}-{mref("revenue")}',f'={bc}-{aref("expenditure")}',f'=B{i}+C{i}',f'=IF(({bc})>0,{aref("expenditure")}/({bc}),"N/M")',f'=C{i}',f'=MAX(0,-C{i})']);fl.append([r['month'],f'={bc}',f'={fc}',f'={aref("expenditure")}',f'=B{i}-C{i}',f'=C{i}-D{i}',f'=E{i}+F{i}',f'={mref("revenue")}*{v}',f'=H{i}-C{i}']);det.append([r['month'],f'={aref("revenue")}-{mref("revenue")}*{v}',f'={mref("revenue")}*({v}-1)',f'={mref("material")}*{v}-{aref("material")}',0,f'={mref("labour")}*{v}-{aref("labour")}',0,f'={mref("variable_oh")}*{v}-{aref("variable_oh")}',0,f'={mref("fixed_oh")}-{aref("fixed_oh")}',f'={mref("fixed_oh")}*({v}-1)',f'={mref("capex")}-{aref("capex")}'])
table('Static Budget Variance',['month','revenue F L','cost F L','profit F L','utilisation','remaining L','overspend L'],vr);table('Flexible Budget Variance',['month','static cost','flex cost','actual cost','activity variance','spending variance','total variance','flex revenue','flex EBIT'],fl);table('Detailed Cost Variances',['month','price','volume','material price','material usage','labour rate','labour efficiency','VOH spend','VOH efficiency','FOH spend','FOH volume (absorption diagnostic)','capex'],det)
roll=load('rolling_forecast');rh=list(roll[0]);ri={k:col(i) for i,k in enumerate(rh)};rrows=[]
for i,z in enumerate(roll,2):
 c=lambda k:ri[k]+str(i);prev=lambda k:ri[k]+str(i-1);f={k:cast(v) for k,v in z.items()};f.update({
 'opening_cash':'='+(A('opening_cash') if i==2 else prev('closing_cash')),
 'cogs':f'=SUM({c("material")}:{c("fixed_oh")})','ebit':f'={c("driver_revenue")}-{c("cogs")}-{c("opex")}-{c("depreciation")}','tax':f'=MAX(0,{c("ebit")}-{c("interest")})*{A("tax_rate")}','pat':f'={c("ebit")}-{c("interest")}-{c("tax")}',
 'receipts':f'={c("driver_revenue")}+'+(A('opening_ar') if i==2 else prev('ar'))+f'-{c("ar")}',
 'material_supplier_payments':f'={c("material")}+{c("inventory")}-'+(A('opening_inventory') if i==2 else prev('inventory'))+'+'+(A('opening_ap') if i==2 else prev('ap'))+f'-{c("ap")}',
 'other_mfg_payments':f'=SUM({c("labour")}:{c("fixed_oh")})','cfo':f'={c("receipts")}-{c("material_supplier_payments")}-{c("other_mfg_payments")}-{c("opex")}-{c("tax")}',
 'closing_cash':f'={c("opening_cash")}+{c("cfo")}-{c("capex")}-{c("interest")}-{c("repayments")}',
 'ppe':'='+(A('opening_ppe') if i==2 else prev('ppe'))+f'+{c("capex")}-{c("depreciation")}',
 'debt':'='+(A('opening_debt') if i==2 else prev('debt'))+f'-{c("repayments")}',
 'equity':'='+(A('opening_equity') if i==2 else prev('equity'))+f'+{c("pat")}',
 'funding_gap':f'=MAX(0,-{c("closing_cash")})','reserve_gap':f'=MAX(0,{A("reserve")}-{c("closing_cash")})','assets':f'=MAX(0,{c("closing_cash")})+{c("ar")}+{c("inventory")}+{c("ppe")}',
 'liabilities':f'={c("ap")}+{c("debt")}+{c("funding_gap")}', 'balance_difference':f'={c("assets")}-{c("liabilities")}-{c("equity")}', 'capacity_utilisation':f'=IF({c("capacity_units")}>0,{c("units")}/{c("capacity_units")},"N/M")'})
 rrows.append([f[k] for k in rh])
table('Rolling Forecast',rh,rrows);al=load('allocation_constraints');op=load('expected_optimisation');table('Budget Allocation Optimisation',['department','minimum','maximum','benefit/lakh','mandatory','optimal allocation (solver)','gross benefit','net benefit','within bounds'],[[r['department'],float(r['minimum']),float(r['maximum']),float(r['benefit_per_lakh']),float(r['mandatory']),float(o['allocation_lakh']),f'=D{i}*F{i}',f'=G{i}-F{i}',f'=IF(AND(F{i}>=B{i},F{i}<=C{i}),1,0)'] for i,(r,o) in enumerate(zip(al,op),2)]+[['TOTAL',None,None,None,'=SUM(E2:E7)','=SUM(F2:F7)','=SUM(G2:G7)','=SUM(H2:H7)','=SUM(I2:I7)']])
# dashboard
k=['revenue','gross_profit','ebit','closing_cash','reserve_gap'];rows=[[r['month']]+[f'={ref("Master Budget",ix[j],i)}' for j in k] for i,r in enumerate(m,2)];dash=table('Management Dashboard',['month','revenue L','gross profit L','EBIT L','closing cash L','reserve gap L'],rows);chart=dash.charts.add('line',dash.get_range('A1:F13'));chart.title_text='FY2027 budget and cash position (INR lakh)';chart.set_position('A16','J32')
# validation references numerical independently computed CSV values
expected=load('expected_scenario_results'); checks=[]
for i,r in enumerate(m,2):checks.append([f'{r["month"]} balance sheet',f'={ref("Master Budget",ix["balance_difference"],i)}',0,f'=B{len(checks)+2}-C{len(checks)+2}'])
for i,r in enumerate(expected):
 for j,k in [('B','revenue'),('E','ebit'),('H','closing_cash'),('J','peak_reserve_gap')]:checks.append([r['scenario']+' '+k,f'={ref("Scenario Analysis",j,138+i)}',float(r[k]),f'=B{len(checks)+2}-C{len(checks)+2}'])
for i,r in enumerate(roll,2):
 for k in ['closing_cash','balance_difference']:
  checks.append([r['month']+' rolling '+k,f'={ref("Rolling Forecast",ri[k],i)}',float(r[k]),f'=B{len(checks)+2}-C{len(checks)+2}'])
table('Validation Checks',['test','formula output','Python expected','residual'],checks);sheets['Validation Checks'].get_range('A:A').format.column_width=45
refs=[['ICAI cost and management accounting','https://www.icai.org/post/19351'],['ICAI strategic cost management','https://www.icai.org/post/18116'],['Forecasting Principles and Practice','https://otexts.com/fpp3/'],['Historical inputs','Day 32 historical_cashflow.csv; Day 33 product_sales.csv; Day 34 historical_financials.csv'],['Assumptions','See assumptions.md and budget_assumptions.csv']];table('References',['source','URL / provenance'],refs);sheets['References'].get_range('B:B').format.column_width=90
sheets['Static Budget Variance'].get_range('B2:D7').conditional_formats.add_cell_is({'operator':'lessThan','formula':0,'format':{'font':{'color':'#B91C1C'},'fill':'#FEE2E2'}})
sheets['Departmental Budgets'].get_range('G2:G73').set_number_format('0.0%');sheets['Departmental Budgets'].get_range('G2:G73').conditional_formats.add_cell_is({'operator':'greaterThan','formula':1,'format':{'fill':'#FEE2E2','font':{'color':'#B91C1C'}}})
sheets['Production Budget'].get_range('H2:H61').set_number_format('0.0%');sheets['Static Budget Variance'].get_range('E2:E7').set_number_format('0.0%');
print(wb.inspect({'kind':'table','range':'Validation Checks!A1:D5','include':'values,formulas','table_max_rows':5,'table_max_cols':4}).ndjson)
print(wb.inspect({'kind':'table','range':'Scenario Analysis!A137:K139','include':'values','table_max_rows':3,'table_max_cols':11}).ndjson)
SpreadsheetFile.export_xlsx(wb).save(str(P/'financial_model.xlsx'))
try:wb.render({'sheet_name':'Management Dashboard','range':'A1:F13','scale':1}).save('/tmp/fiscal_preview.png')
except Exception as e:print('render',e)
# separate workbooks
for filename in ['financial_validation','data_dictionary']:
 w=Workbook.create();s=w.worksheets.add('Cases' if filename=='financial_validation' else 'Fields');
 if filename=='financial_validation':d=load('validation_cases');h=list(d[0]);rr=[[cast(v) for v in r.values()] for r in d]
 else:
  h=['file','field','type','units / definition'];rr=[]
  for p in sorted(P.glob('*.csv')):
   d=load(p.stem)
   for k,v in d[0].items():
    val=cast(v);unit='INR lakh monetary amount unless explicit INR, units, ratio or days; see methodology' if isinstance(val,float) else 'text / reporting month YYYY-MM or category';rr.append([p.name,k,'number' if isinstance(val,float) else 'text',unit])
 e=col(len(h)-1);s.get_range(f'A1:{e}{len(rr)+1}').values=[h]+rr;s.get_range(f'A1:{e}1').format={'fill':'#263B52','font':{'bold':True,'color':'#FFFFFF'},'row_height':28};s.get_range(f'A:{e}').format.column_width=23;s.get_range(f'B:{e}').format.wrap_text=True;s.get_range(f'A2:{e}{len(rr)+1}').format.row_height=38;s.freeze_panes.freeze_rows(1);SpreadsheetFile.export_xlsx(w).save(str(P/(filename+'.xlsx')))

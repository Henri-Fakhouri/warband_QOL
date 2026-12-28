import contextlib
out=Path(__file__).parent
with open(out/'fields.txt','w') as f,contextlib.redirect_stdout(f):
 for name in ['mbPartyWindow','mbPartyWindowMode','mbPartyStack','mbParty','mbPartyWindowAction','mbPartyMenu','rglPartyMenuWidget']:show(name)
 for i,b in types.items():
  if b'mbPartyWindow' in b and len(b)<100:print(hex(i),b)
for a,v in sy.items():
 if re.match(r'^\?\w+@mbPartyWindow@@|^\?(getNum|upgradeParty|getRandomUpgrade|getUpgrade|getMaxNum|getFiltered|isPrisoner|addExperienceToStack).*?@(mbParty|mbGame)',v):
  with open(out/(v.split('@')[0][1:]+'.txt'),'w') as f,contextlib.redirect_stdout(f):
   print(hex(a),v);dis(v,0,min([i-a for i in sy if i>a]+[18000]))

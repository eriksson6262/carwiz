// Škody vs. pojištění po RZ – spouštět v přihlášené záložce Renteonu (CZ rxauto.s3 / SK cwslovakia.s6) přes javascript_tool.
// Nic nezapisuje. Výstup obsahuje jména klientů → nikam necommitovat, jen do přehledu pro Erika.
//
// Použití:  await RS.init();  await RS.car('8H82873', '01.06.2026', '30.11.2026')
// Vrací: { rz, carId, model, remark, acts:[…], contracts:[…], damages:[…], sum:{…} }
//  - acts      = aktivity vozu (pronájem, Dlouhodobka, Převod, servis…) s km a daty
//  - contracts = smlouvy v období: číslo, klient, partner/broker, od–do, km, měna,
//                pojištění (TotalInsurance), spoluúčast klienta (InsuranceFranchiseAmountNett, 0 = plné krytí),
//                účtovaná škoda (služby 16 „Poškození“ + 5 „Zpracování poškození“, s DPH), DamageAmount, Total
//  - damages   = záznamy v modulu Poškození (datum, smlouva, položky)
window.RS = (() => {
  const h = () => angular.element(document.body).injector().get('$http');
  const d = s => { if (!s) return null; const m = s.match(/(\d\d)\.(\d\d)\.(\d{4})/); return m ? new Date(+m[3], m[2] - 1, +m[1]) : null; };
  const pages = async (base, max = 200) => { const out = []; for (let i = 1; i <= max; i++) { const r = await h().get(base + '&pageSize=500&pageIndex=' + i); out.push(...r.data); if (r.headers('x-has-next-page') !== 'true') break; } return out; };
  const S = { cars: null, dmg: null };
  return {
    S,
    async init() {
      S.cars = await pages('api/car/getSimpleList?x=1');
      S.dmg = await pages('api/damage/getSimpleList?isActive=true&sortDirection=DESC&sortProperty=Id', 40);
      return { cars: S.cars.length, damages: S.dmg.length };
    },
    async car(rz, from = '01.01.2026', to = '31.12.2099') {
      rz = rz.replace(/\s/g, '').toUpperCase();
      const c = S.cars.find(x => x.RegistrationPlateNumber === rz);
      if (!c) return { rz, notFound: true };
      const F = d(from), T = d(to);
      const acts = (await h().get('api/carActivity/getSimpleList?CarId=' + c.Id)).data;
      const inWin = a => { const o = d(a.DateOut), i = d(a.DateIn) || new Date(); return o <= T && i >= F; };
      const contracts = [];
      for (const a of acts.filter(a => a.BookingId && inWin(a))) {
        const r = (await h().get('api/booking/' + a.BookingId)).data;
        let dmg = 0; (r.Services || []).forEach(s => { if (s.IsSelected && (s.ServiceTypeId === 16 || s.ServiceTypeId === 5)) (s.ServicePrices || []).forEach(p => dmg += (p.AmountTotal || 0)); });
        const ins = (r.Services || []).filter(s => s.IsSelected && /pojišt|poistenie|CDW|SCDW|krytí|insurance/i.test(s.Name || '')).map(s => s.Name);
        contracts.push({ n: a.BookingNumber, typ: a.BookingSubTypeName, klient: a.BookingClientName, partner: a.BookingPartner,
          od: a.DateOut, do: a.DateIn, kmOut: a.MilesOut, kmIn: a.MilesIn, mena: r.CurrencyCode || a.BookingCurrency,
          pojisteni: r.TotalInsurance, pojSluzby: ins, spoluucastNet: r.InsuranceFranchiseAmountNett,
          skodaUctovana: Math.round(dmg * 100) / 100, damageAmount: r.DamageAmount, total: r.Total });
      }
      const damages = [];
      for (const x of S.dmg.filter(x => x.Car && x.Car.RegistrationPlateNumber === rz)) {
        const r = (await h().get('api/damage/' + x.Id)).data;   // popis položek (např. „Scratched right rear alloy wheel“)
        damages.push({ id: x.Id, datum: x.DateOfDamage, smlouva: x.BookingNumber, aktivita: x.CarActivityDefinitionName,
          popis: (r.DamageItems || []).map(i => i.Description).filter(Boolean).join('; '), spoluucast: r.FranchiseAmount });
      }
      const sum = contracts.reduce((s, k) => { s.pojisteni += k.pojisteni || 0; s.skody += k.skodaUctovana || 0; return s; }, { pojisteni: 0, skody: 0 });
      return { rz, carId: c.Id, model: c.CarModelName, remark: c.InternalRemark, status: c.Status,
        acts: acts.filter(inWin).map(a => [a.CarActivityDefinitionName, a.DateOut, a.DateIn, a.MilesOut, a.MilesIn, a.BookingNumber]),
        contracts, damages, sum };
    }
  };
})();

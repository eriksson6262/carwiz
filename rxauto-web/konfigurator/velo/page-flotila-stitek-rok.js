// Flotila (/vypis-auta) – úryvek vložený na začátek $w.onReady v kódu stránky (public/pages/ie56l.js).
// Štítek na kartě (#statusBox / #statusText, v editoru navázaný na pole palivo) ukazuje modelový rok z pole modelovyRok.
// Napojení na CMS v editoru nejde přepojit (panel se nenačte), proto se text přepíše kódem; bez roku se štítek skryje.
$w('#carRepeater').onItemReady(($item, itemData) => {
	const nastavRok = () => {
		const rok = itemData.modelovyRok;
		if (rok) { $item('#statusText').text = String(rok); $item('#statusBox').show(); }
		else { $item('#statusBox').hide(); }
	};
	nastavRok();
	setTimeout(nastavRok, 0);
});

// 2026-12-05: pořadí – na začátek $w.onReady v ie56l.js:
// auta (Auta.poradiFlotila = 10) před obytnými vozy, přívěsem a skútrem (90), uvnitř skupiny od nejnovějších.
$w('#dataset1').onReady(() => {
	$w('#dataset1').setSort(wixData.sort().ascending('poradiFlotila').descending('_createdDate'));
});

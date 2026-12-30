// Carbon abatement evidence page. EUA and KAU prices are linked, not stored:
// republishing them needs a licence from EEX and KRX.
(() => {
    const host = document.getElementById('carbon-impact');
    fetch('/public/data/ccus_ep.json', { cache: 'no-cache' })
        .then((r) => { if (!r.ok) throw Error(r.status); return r.json(); })
        .then((d) => { window.ResourceStudy.install(d); host.innerHTML = window.ResourceStudy.impact(); })
        .catch(() => { host.textContent = '탄소 감축 자료를 불러오지 못했습니다.'; });
})();

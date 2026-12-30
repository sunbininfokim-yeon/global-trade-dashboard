/** Text helpers shared by the coal roadmap, measures and freight cards. */
(function () {
    'use strict';
    const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    // Amounts with a unit; years, dates and plant numbers (5호기) are not amounts.
    const AMOUNT = /\d[\d,.]*(?:~\d[\d,.]*)?(?:억(?: ?\d[\d,]*만)?|만)? ?(?:GWh|TWh|GW|MW|톤|%|기(?![가-힣]{2}))/g;
    /** Escaped text with its amounts in bold. */
    const strong = (v) => esc(v).replace(AMOUNT, '<b class="cm-num">$&</b>');
    window.CardFormat = { esc, strong };
}());

const signals = [
  ['support', /^(?:support(?:s|ed|ing)? (?:the )?(?:(?:passage|enactment|adoption|implementation) of )?|support for |in support of |urg(?:e|es|ed|ing) (?:Congress |the agency )?to (?:pass|adopt|enact) )$/i],
  ['oppose', /^(?:oppos(?:e|es|ed|ing) (?:the )?(?:(?:passage|enactment|adoption|implementation) of )?|(?:in )?opposition to |urg(?:e|es|ed|ing) (?:Congress |the agency )?to reject )$/i],
  ['amend', /^(?:amend(?:s|ed|ing)? |request(?:s|ed|ing)? (?:an? )?amendments? to |seek(?:s|ing)? amendments? to )$/i],
  ['delay', /^(?:delay(?:s|ed|ing)? (?:the )?(?:implementation of )?|request(?:s|ed|ing)? (?:a )?(?:delay|postponement) (?:in (?:the )?implementation|of (?:the )?implementation) of )$/i],
  ['strengthen', /^strengthen(?:s|ed|ing)? (?:the )?(?:requirements of )?$/i],
];

export function positionFromEvidence(row) {
  const {before, after, raw_reference: reference, starts_at_beginning: fromStart, client_name: client} = row;
  const available = typeof before === 'string' && typeof after === 'string' && !!reference;
  const excerpt = available ? before + reference + after : null;
  let position = 'unconfirmed';
  let statement = null;
  if (available && client) {
    // Require the start of a clause. FARA PDFs can quote a third party, so
    // only attribute their statements when the named client is the subject.
    const boundary = [...before.matchAll(/(?:;|[.!?](?=\s+[A-Z])|\n\s*\n)/g)].at(-1);
    const heading = before.slice(boundary ? boundary.index+1 : 0).trimStart();
    const conditional = /\b(?:only if|provided that|subject to|except(?: for)?|unless|but|with amendments?|with changes?|conditional on)\b/i;
    const qualifiedTarget = /^\s*(?:['’]s\b|\([^)]{0,45}\)\s*)?\s*(?:§|sections?\b|subsections?\b|provisions?\b|amendments?\b)/i;
    const namedClient = heading.toLowerCase().startsWith(client.toLowerCase() + ' ');
    if ((boundary || fromStart) && (row.source === 'lda' || namedClient)
      && !conditional.test(after) && !qualifiedTarget.test(after)) {
      const direct = namedClient ? heading.slice(client.length).trimStart() : heading.replace(/^we\s+/i,'');
      position = signals.find(([, pattern]) => pattern.test(direct.replace(/\s+/g,' ')))?.[0] ?? position;
      if (position !== 'unconfirmed') statement = heading + reference;
    }
  }
  const {before:_before, after:_after, starts_at_beginning:_start, ...metadata} = row;
  return {...metadata, position, statement, excerpt};
}

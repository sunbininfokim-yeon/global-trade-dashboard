'use strict';

const { parseDateOnly, parseTimestamp } = require('./sync-utils');

const SECTION_232 = /\b(?:section\s+232\b|19\s+U\.?\s*S\.?\s*C\.?\s*(?:§\s*)?1862\b)/i;
const MINIMUM_IMPORT_PRICE = /\bminimum import prices?\b/i;
const NOTICE_TERMS = ['"section 232"', '"19 U.S.C. 1862"', '"minimum import price"'];
const DOCUMENT_NUMBER = /^\d{4}-\d+$/;
const TRADE_CONTEXT = /\b(?:imports?|importers?|importation|tariffs?|duties|customs|trade)\b/i;
const TRADE_AGENCY = /\b(?:commerce|industry and security|international trade commission|international trade administration|trade representative|customs and border protection|homeland security|treasury|foreign[- ]trade zones board)\b/i;
const UNRELATED_NOTICE = /^(?:Foreign[- ]Trade Zone\b|Privacy Act\b)|\b(?:antidumping|countervailing duty)\b/i;

function documentType(item, document) {
  const type = String(document.type || item.type || '').trim().toUpperCase();
  if (['PRESDOCU', 'PRESIDENTIAL DOCUMENT'].includes(type)
      && (document.proclamation_number || /^proclamation$/i.test(document.subtype || ''))) {
    return 'PROCLAMATION';
  }
  return type === 'PROPOSED RULE' ? 'PRORULE' : type;
}

function noticeInScope(item, document) {
  const text = [document.title, document.abstract, document.action, document.scope_evidence].join(' ');
  // 관보 검색은 초록에 생략된 본문도 조회한다. 본문이 일치해도 통상 문맥이 있는 공고만 받는다.
  return MINIMUM_IMPORT_PRICE.test(text) || (TRADE_CONTEXT.test(text)
    && (SECTION_232.test(text) || NOTICE_TERMS.includes(item.discoveryTerm)));
}

function sourceRow(item, document, source = 'federalregister.gov', verifiedCitation = false) {
  const type = documentType(item, document);
  if (!['PROCLAMATION', 'NOTICE'].includes(type)) return null;
  if (type === 'NOTICE') {
    const agencyNames = document.agency_names || (document.agencies || []).map(agency => agency.name || agency.raw_name || '');
    // 일반 FTZ·개인정보·AD/CVD 공고에서 232조를 부수적으로 언급한 경우는 제외한다.
    if (UNRELATED_NOTICE.test(document.title || item.title || '')
        || (agencyNames.some(Boolean) && !agencyNames.some(name => TRADE_AGENCY.test(name)))
        || (!verifiedCitation && !noticeInScope(item, document))) return null;
  }
  const id = document.document_number || item.document_number;
  const publication = parseDateOnly(document.publication_date || item.publication_date);
  const title = document.title || item.title;
  if (typeof id !== 'string' || !id || !publication || !title) return null;
  const number = String(document.proclamation_number || '');
  const proclamationNumber = /^\d+$/.test(number) ? number : null;
  const heading = type === 'PROCLAMATION' && proclamationNumber && !/^proclamation\s+\d+/i.test(title)
    ? `Proclamation ${proclamationNumber} — ${title}` : title;
  const govinfo = `https://www.govinfo.gov/content/pkg/FR-${publication}`;
  const referenceText = [title, document.abstract, document.scope_evidence].join(' ');
  const cited = [...new Set([
    ...[...referenceText.matchAll(/\bProclamation\s+(\d{4,6})\b/gi)].map(match => match[1]),
    ...(Array.isArray(document.cited_proclamation_numbers) ? document.cited_proclamation_numbers : []),
  ])].filter(value => /^\d{4,6}$/.test(value) && value !== proclamationNumber);
  const raw = { source, document_number: id };
  if (source === 'federalregister.gov') raw.api_url = `https://www.federalregister.gov/api/v1/documents/${id}.json`;
  if (NOTICE_TERMS.includes(item.discoveryTerm)) raw.matched_official_search_term = item.discoveryTerm;
  raw.official_type = type;
  if (proclamationNumber) raw.proclamation_number = proclamationNumber;
  if (cited.length) raw.cited_proclamation_numbers = cited;
  if (document.signing_date) raw.signing_date = parseDateOnly(document.signing_date);
  if (document.agency_names?.length) raw.agency_names = document.agency_names;
  const useGovInfo = source === 'govinfo.gov';
  return {
    regulation_id: id,
    document_number: id,
    document_type: type,
    title: heading,
    abstract: document.abstract || null,
    action_text: document.action || null,
    publication_date: publication,
    effective_on: parseDateOnly(document.effective_on),
    comments_close_on: parseDateOnly(document.comments_close_on),
    federal_register_url: useGovInfo ? `${govinfo}/html/${id}.htm`
      : document.html_url || item.html_url || `https://www.federalregister.gov/d/${id}`,
    pdf_url: useGovInfo ? `${govinfo}/pdf/${id}.pdf` : document.pdf_url || item.pdf_url || null,
    citation: document.citation || document.citation_string || null,
    source_updated_at: parseTimestamp(document.last_modified || publication),
    raw_source: raw,
  };
}

function archiveRows(records) {
  if (!Array.isArray(records)) throw new Error('GovInfo manifest must contain a documents array');
  const proclamationNumbers = new Set(records.filter(document => document?.archive_type === 'PROCLA'
    && SECTION_232.test(document.scope_evidence || '')).map(document => document.proclamation_number));
  const rows = new Map();
  for (const document of records) {
    if (!document || !DOCUMENT_NUMBER.test(document.document_number || '')
        || !['PROCLA', 'NOTICE'].includes(document.archive_type)) {
      throw new Error('Invalid Federal Register document in GovInfo manifest');
    }
    const item = document.archive_type === 'PROCLA'
      ? { type: 'PRESDOCU' } : { type: 'NOTICE' };
    const verifiedCitation = item.type === 'NOTICE'
      && Array.isArray(document.cited_proclamation_numbers)
      && document.cited_proclamation_numbers.some(number => proclamationNumbers.has(number));
    const row = sourceRow(item, { ...document, type: item.type }, 'govinfo.gov', verifiedCitation);
    if (!row || (item.type === 'PRESDOCU'
        && (!row.raw_source.proclamation_number || !SECTION_232.test(document.scope_evidence || '')))) {
      throw new Error(`Invalid or out-of-scope GovInfo document: ${document.document_number}`);
    }
    rows.set(row.document_number, row);
  }
  return [...rows.values()];
}

module.exports = { archiveRows, documentType, NOTICE_TERMS, sourceRow };

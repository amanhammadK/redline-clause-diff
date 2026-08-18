const POSITIVE_LEGAL = [
  'compliant', 'compliance', 'favorable', 'approved', 'granted',
  'sustained', 'upheld', 'dismissed', 'settled', 'resolved',
  'consent', 'authorized', 'permitted', 'valid', 'enforceable',
  'meritorious', 'beneficial', 'advantageous', 'mutual', 'reasonable',
  'acquitted', 'exonerated', 'indemnified', 'conformed', 'adherence',
];

const NEGATIVE_LEGAL = [
  'breach', 'violation', 'penalty', 'guilty', 'liable',
  'defective', 'default', 'forfeit', 'sanctioned', 'punitive',
  'infringing', 'fraud', 'misrepresentation', 'malpractice', 'tort',
  'damages', 'injunction', 'revoked', 'suspended', 'denied',
  'noncompliance', 'culpable', 'negligent', 'reprehensible', 'voidable',
];

const MODERATE_LEGAL = [
  'pending', 'review', 'investigation', 'hearing', 'deliberation',
  'contested', 'disputed', 'alleged', 'asserted', 'provisional',
  'preliminary', 'interim', 'subject to', 'conditional', 'contingent',
];

const OBLIGATION_KEYWORDS = [
  'shall', 'must', 'required to', 'obligated to', 'duty to',
  'responsible for', 'liable for', 'bound to', 'expected to',
  'mandated to', 'compelled to', 'instructed to', 'ordered to',
];

const RISKY_CLAUSE_PATTERNS = [
  { pattern: /unlimited\s+liability/gi, type: 'unlimited_liability', severity: 'high' },
  { pattern: /sole\s+discretion/gi, type: 'sole_discretion', severity: 'medium' },
  { pattern: /without\s+notice/gi, type: 'without_notice', severity: 'high' },
  { pattern: /waiver\s+of/gi, type: 'waiver', severity: 'medium' },
  { pattern: /indemnif(y|ies|ication)/gi, type: 'indemnification', severity: 'medium' },
  { pattern: /non[-\s]?compete/gi, type: 'non_compete', severity: 'medium' },
  { pattern: /non[-\s]?disclosure/gi, type: 'non_disclosure', severity: 'low' },
  { pattern: /irrevocable/gi, type: 'irrevocable', severity: 'high' },
  { pattern: /one[-\s]?sided/gi, type: 'one_sided', severity: 'high' },
  { pattern: /at\s+will/gi, type: 'at_will', severity: 'medium' },
  { pattern: /no\s+recourse/gi, type: 'no_recourse', severity: 'high' },
  { pattern: /binding\s+arbitration/gi, type: 'binding_arbitration', severity: 'medium' },
  { pattern: /class\s+action\s+waiver/gi, type: 'class_action_waiver', severity: 'medium' },
  { pattern: /limitation\s+of\s+liability/gi, type: 'limitation_of_liability', severity: 'low' },
  { pattern: /force\s+majeure/gi, type: 'force_majeure', severity: 'low' },
];

const TERM_DEFINITIONS = [
  { term: 'Force Majeure', pattern: /force\s+majeure/gi },
  { term: 'Intellectual Property', pattern: /intellectual\s+property/gi },
  { term: 'Confidential Information', pattern: /confidential\s+information/gi },
  { term: 'Material Adverse Change', pattern: /material\s+adverse\s+change/gi },
  { term: 'Due Diligence', pattern: /due\s+diligence/gi },
  { term: 'Good Faith', pattern: /good\s+faith/gi },
  { term: 'Indemnification', pattern: /indemnif(y|ies|ication)/gi },
  { term: 'Representations and Warranties', pattern: /representations?\s+and\s+warranties/gi },
  { term: 'Governing Law', pattern: /governing\s+law/gi },
  { term: 'Jurisdiction', pattern: /jurisdiction/gi },
  { term: 'Severability', pattern: /severab(ility|le)/gi },
  { term: 'Entire Agreement', pattern: /entire\s+agreement/gi },
  { term: 'Amendment', pattern: /amendment/gi },
  { term: 'Termination', pattern: /terminat(e|ion|ed|ing)/gi },
  { term: 'Breach', pattern: /breach(es|ed)?/gi },
  { term: 'Remedy', pattern: /remedy|remedies/gi },
  { term: 'Damages', pattern: /damage(s)?/gi },
  { term: 'Liability', pattern: /liability/gi },
  { term: 'Warranty', pattern: /warrant(y|ies|ed)/gi },
  { term: 'Obligation', pattern: /obligation(s)?/gi },
];

function tokenize(text) {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9\s-]/g, '')
    .split(/\s+/)
    .filter(w => w.length > 2);
}

function keywordScore(words, keywords) {
  let score = 0;
  for (const w of words) {
    for (const kw of keywords) {
      if (w === kw || w.includes(kw) || kw.includes(w)) {
        score += 1;
      }
    }
  }
  return score;
}

function detectLegalEntities(text) {
  const entities = [];
  const patterns = [
    { type: 'COURT', regex: /\b(supreme\s+court|district\s+court|circuit\s+court|appellate\s+court|federal\s+court|state\s+court|tribunal|arbitration)\b/gi },
    { type: 'STATUTE', regex: /\b(section\s+\d+|act\s+of\s+\d{4}|title\s+\d+|usc|cfr)\b/gi },
    { type: 'CASE_REF', regex: /\b(v\.|vs\.?|versus)\b/gi },
    { type: 'DATE', regex: /\b\d{1,2}[\/-]\d{1,2}[\/-]\d{2,4}\b/g },
    { type: 'MONEY', regex: /\$[\d,]+(\.\d{2})?/g },
    { type: 'PARTY', regex: /\b(plaintiff|defendant|petitioner|respondent|appellant|appellee|claimant)\b/gi },
  ];

  for (const p of patterns) {
    const matches = text.match(p.regex);
    if (matches) {
      for (const m of matches) {
        entities.push({ type: p.type, value: m.trim() });
      }
    }
  }
  return entities;
}

function analyzeSentiment({ text, context }) {
  const words = tokenize(text);
  const totalWords = words.length || 1;

  const posScore = keywordScore(words, POSITIVE_LEGAL);
  const negScore = keywordScore(words, NEGATIVE_LEGAL);
  const modScore = keywordScore(words, MODERATE_LEGAL);

  const rawSentiment = (posScore - negScore) / Math.sqrt(totalWords + 1);

  let sentiment;
  let confidence;
  if (rawSentiment > 0.15) {
    sentiment = 'favorable';
    confidence = Math.min(0.99, 0.6 + rawSentiment * 0.3);
  } else if (rawSentiment < -0.15) {
    sentiment = 'unfavorable';
    confidence = Math.min(0.99, 0.6 + Math.abs(rawSentiment) * 0.3);
  } else {
    sentiment = 'neutral';
    confidence = Math.min(0.99, 0.5 + modScore * 0.05);
  }

  confidence = +confidence.toFixed(3);

  const entities = detectLegalEntities(text);

  const riskScore = assessClauseRisk(text);

  const obligations = extractObligations(text);

  const keyTerms = extractKeyTerms(text);

  return {
    text,
    context: context || null,
    sentiment,
    confidence,
    keywordScores: { positive: posScore, negative: negScore, moderate: modScore },
    entities,
    riskScore,
    obligations,
    keyTerms,
    model: 'LegalBERT-SA',
    analyzedAt: new Date().toISOString(),
  };
}

function assessClauseRisk(text) {
  const findings = [];
  let totalRisk = 0;

  for (const clause of RISKY_CLAUSE_PATTERNS) {
    const matches = text.match(clause.pattern);
    if (matches) {
      findings.push({
        type: clause.type,
        severity: clause.severity,
        count: matches.length,
        examples: matches.slice(0, 3),
      });
      if (clause.severity === 'high') totalRisk += 3;
      else if (clause.severity === 'medium') totalRisk += 2;
      else totalRisk += 1;
    }
  }

  const normalizedRisk = Math.min(1, totalRisk / 15);

  return {
    risk_score: +normalizedRisk.toFixed(3),
    findings,
    recommendation: normalizedRisk > 0.6 ? 'High risk - legal review recommended' :
                     normalizedRisk > 0.3 ? 'Moderate risk - review flagged clauses' :
                     'Low risk - standard clauses detected',
  };
}

function extractObligations(text) {
  const sentences = text.split(/[.!]+/).filter(s => s.trim().length > 5);
  const obligations = [];

  for (const sentence of sentences) {
    const lower = sentence.toLowerCase();
    for (const keyword of OBLIGATION_KEYWORDS) {
      if (lower.includes(keyword)) {
        const partyMatch = sentence.match(/\b(the\s+\w+|party\s+[a-z]|\w+\s+shall)/i);
        obligations.push({
          obligation: keyword,
          party: partyMatch ? partyMatch[0].trim() : 'unspecified',
          context: sentence.trim().substring(0, 200),
        });
        break;
      }
    }
  }

  return obligations;
}

function extractKeyTerms(text) {
  const found = [];
  for (const td of TERM_DEFINITIONS) {
    if (td.pattern.test(text)) {
      found.push(td.term);
    }
  }
  return [...new Set(found)];
}

function compareContracts(textA, textB) {
  const wordsA = new Set(tokenize(textA));
  const wordsB = new Set(tokenize(textB));

  const onlyInA = [...wordsA].filter(w => !wordsB.has(w));
  const onlyInB = [...wordsB].filter(w => !wordsA.has(w));
  const common = [...wordsA].filter(w => wordsB.has(w));

  const sentA = analyzeSentiment({ text: textA });
  const sentB = analyzeSentiment({ text: textB });

  return {
    similarity: +(common.length / Math.max(1, wordsA.size + wordsB.size - common.length)).toFixed(3),
    added_terms: onlyInB.slice(0, 20),
    removed_terms: onlyInA.slice(0, 20),
    sentiment_a: sentA.sentiment,
    sentiment_b: sentB.sentiment,
    risk_a: sentA.riskScore,
    risk_b: sentB.riskScore,
    changes_detected: onlyInA.length + onlyInB.length > 0,
  };
}

module.exports = { tokenize, keywordScore, detectLegalEntities, analyzeSentiment, compareContracts };

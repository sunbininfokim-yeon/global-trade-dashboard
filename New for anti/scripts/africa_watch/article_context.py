"""Conservative labels for article discovery. Mentions never establish an alliance."""
import re
import unicodedata


def norm(value):
    plain = re.sub(r'[\u0300-\u036f]', '', unicodedata.normalize('NFKD', value.casefold()))
    return ' ' + re.sub('[^a-z0-9]+', ' ', plain).strip() + ' '


# Exclude the subject country per desk. EU is a separate institution in sponsors.
COUNTRIES = {
    'rw': '르완다|Rwanda|Rwandan|Rwandais|Rwandaise|Rwandaises|Ruanda|ruandeses|ruandesas|ruandês',
    'cd': '콩고민주공화국|DRC|RDC|DR Congo|Democratic Republic of the Congo',
    'sd': '수단|Sudan|Sudanese|Soudan|Sudão', 'mz': '모잠비크|Mozambique|Moçambique',
    'ae': '아랍에미리트|UAE|United Arab Emirates|Emirati|Emirats arabes unis|Emirados Árabes Unidos',
    'eg': '이집트|Egypt|Egyptian|Egypte|Egito', 'ir': '이란|Iran|Iranian|Irã',
    'et': '에티오피아|Ethiopia|Ethiopian|Ethiopie|Etiopia',
    'td': '차드|Chad|Chadian|Tchad', 'er': '에리트레아|Eritrea|Eritrean',
    'ss': '남수단|South Sudan|South Sudanese|Soudan du Sud|Sudão do Sul',
    'za': '남아프리카공화국|South Africa|South African|Afrique du Sud|África do Sul',
    'cf': '중앙아프리카공화국|Central African Republic|Centrafrique',
    'ug': '우간다|Uganda|Ugandan|Ouganda|Ougandais', 'bi': '부룬디|Burundi|Burundian|Burundais',
    'ke': '케냐|Kenya|Kenyan', 'tz': '탄자니아|Tanzania|Tanzanian|Tanzanie',
    'ao': '앙골라|Angola|Angolan', 'zm': '잠비아|Zambia|Zambie',
    'zw': '짐바브웨|Zimbabwe', 'mw': '말라위|Malawi', 'ly': '리비아|Libya|Libyan',
    'us': '미국|United States|USA|Etats Unis|Estados Unidos|américain|américaine',
    'gb': '영국|United Kingdom|UK|Britain|British|Royaume Uni|Reino Unido',
    'fr': '프랑스|France|French|française|França', 'de': '독일|Germany|German|Allemagne|Alemanha',
    'be': '벨기에|Belgium|Belgique|Belgian', 'pt': '포르투갈|Portugal|Portuguese|português|portuguesa',
    'au': '호주|Australia|Australian|Austrália', 'ca': '캐나다|Canada|Canadian',
    'co': '콜롬비아|Colombia|Colombian|Colombians|Colombie', 'cn': '중국|China|Chinese|Chine',
    'ru': '러시아|Russia|Russian|Russie', 'tr': '튀르키예|Turkey|Turkish|Türkiye|Turquie',
    'qa': '카타르|Qatar|Qatari', 'sa': '사우디아라비아|Saudi Arabia|Saudi|Arabie saoudite',
    'il': '이스라엘|Israel|Israeli', 'bh': '바레인|Bahrain|Bahraini',
    'in': '인도|India|Indian', 'jp': '일본|Japan|Japanese|Japon',
    'nl': '네덜란드|Netherlands|Pays Bas', 'ch': '스위스|Switzerland|Suisse',
    'se': '스웨덴|Sweden|Suède', 'no': '노르웨이|Norway|Norvège', 'it': '이탈리아|Italy|Italie',
}
OTHER_MINES = {
    'SDN': {'mridan': '므리단 금광|Mridan mine|Mridan gold mine',
            'karkara': '카르카라 금광|Karkara gold mine|Karkara mine',
            'oni': '오니 엘다칸 광산|Oni El Dakkan mine'},
    'MOZ': {'ntola': '은톨라 금광|Ntola gold mine|mina de ouro de Ntola',
            'seis': '세이스 카루스 금 채굴지|Seis Carros gold diggings'},
}
# Nearby mining is a lead only. Place and mineral must both occur locally.
NEARBY = {
    'balama': ('balama', r'graphite|grafite|mining|mineracao'),
    'montepuez': ('montepuez|namanhumbir', r'ruby|rubies|rubis|mining|mineracao'),
    'taqula': ('talodi|talawdi|taqula|takola', r'gold|mining|mine'),
    'bajoun': ('bajoun|gadeer|gedeir|gedir', r'gold|mining|mine'),
    'rubaya': ('rubaya', 'coltan|mines?|minier|extraction'),
    'bisie': ('bisie|mpama', 'etain|tin|mines?|minier'),
    'lomera': ('lomera|luhihi', 'gold|mines?|minier|aurifere|orpaillage'),
    'twangiza': ('twangiza', 'gold|mine|minier|aurifere'),
    'namoya': ('namoya', 'gold|mine|minier|aurifere'),
}
STANCE = {
    '지원 표현': r'provided (?:military |financial |logistical )?(?:aid|support|assistance)|sent (?:weapons|arms|military aid)|supplied (?:weapons|drones)|deu apoio|a fourni une aide',
    '우려·규탄': r'concern(?:s|ed)?|condemn\w*|deplore\w*|condamn\w*|inquiet\w*|preoccup\w*|preocup\w*|conden\w*|alarmed',
    '중재·외교': r'mediat\w*|mediar|mediacao|diplomat\w*|negotiat\w*|negoci\w*|peace talks|peace deal|talks|ceasefire|cessar fogo|cessez le feu',
    '제재': r'sanctions?|sanctioned|sancoes|embargo',
    '피란·접경': r'refugees?|border|frontiere|fronteira|refugiados|refugies',
}
DENY = re.compile(r'\b(?:den(?:y|ies|ied|ial|ying)|rejects?|rejected|dement\w*|nie|nega\w*|refut\w*)\b')
SUPPORT = re.compile(
    r'\b(?:support(?:ing|ed|s)?|backed|backing|fund(?:ing|ed)|financing|arming|armed by|armed and equipped by|'
    r'train(?:ed|ing)|suppl(?:ied|ying|ies) (?:weaponry|weapons?|arms|drones?|military)|'
    r'arms (?:supplies|transfers?)|military aid|technical assistance|military assistance|joint operations?|'
    r'soutien|soutenu\w*|appui|soutient|suppletifs|finance\w*|fournit|livraisons? d armes|'
    r'apoio|apoia\w*|treinad\w*|treinamento|operacoes conjuntas)\b')
MATERIAL = re.compile(r'\b(?:military support|soutien militaire|military backing|apoio militar|'
                      r'arms supplies|supplying drones|supplied weapons|supplied arms|envio de armas)\b')
NON_MILITARY = re.compile(r'\b(?:support (?:for |to )?(?:the )?(?:peace|ceasefire|refugees|victims|humanitarian|civilians|families|aid)|'
                          r'humanitarian support|support for a ceasefire|soutien humanitaire|apoio humanitario)\b')


STANCE_PATTERNS = {k: re.compile(r'\b(?:'+cue+r')\b') for k, cue in STANCE.items()}
MINING_PATTERNS = {key: (re.compile(r'\b(?:'+place+r')\b'), re.compile(r'\b(?:'+topic+r')\b'))
                   for key, (place, topic) in NEARBY.items()}


def country_text(text):
    # US is also a pronoun and a currency prefix. Avoid turning meeting venues into state actors.
    text = re.sub(r'\bUS\s*\$|\bUS dollars?\b', ' ', text)
    text = re.sub(r'\bU\.?S\b\.?', ' United States ', text)
    text = text.replace('U.A.E.', 'UAE').replace('U.K.', 'UK')
    return re.sub(r'\b(?:Indian Ocean|French language)\b', ' ', text)


def links(text, names, iso, result):
    """Tag co-mentions and their local context without inferring a support direction."""
    text = country_text(text)
    plain = norm(text)
    def hits(group, value):
        return [k for k, aliases in names[group].items() if any(a in value for a in aliases)]
    result.update(related=hits('related', plain), sponsors=[], denials=[], contexts={}, nearby=[])
    if 'ss' in result['related'] and 'sd' in result['related']:
        if 'sd' not in hits('related', re.sub(r'\b(?:south sudanese|south sudan|soudan du sud|sudao do sul)\b', '', plain)):
            result['related'].remove('sd')
    negative = set()
    previous_actors = set()
    candidates = [k for k in names['nearby'] if k not in result['mines']
                  and MINING_PATTERNS[k][0].search(plain)]
    if not (candidates or result['related'] or hits('sponsors', plain)):
        return result
    for line in re.split(r'[!?;\n]+|\.(?:\s+|$)', text):
        sentence = norm(line)
        if not sentence.strip():
            continue
        for key in candidates:
            place, topic = MINING_PATTERNS[key]
            if key not in result['nearby'] and place.search(sentence) and topic.search(sentence):
                result['nearby'].append(key)
        for key in result['related']:
            for alias in names['related'][key]:
                pos = sentence.find(alias)
                if pos == -1:
                    continue
                local = sentence[max(0, pos-55):pos+len(alias)+70]
                for label, cue in STANCE_PATTERNS.items():
                    if cue.search(local):
                        contexts = result['contexts'].setdefault(key, [])
                        if label not in contexts:
                            contexts.append(label)
                break
        actors = set(hits('actors', sentence))
        clean = sentence.replace('rapid support forces', 'rsf')
        cue = SUPPORT.search(NON_MILITARY.sub(' ', clean))
        for key in hits('sponsors', sentence):
            if DENY.search(sentence):
                negative.add(key)
            # A government objecting to someone else's support is not the donor.
            pos = min(sentence.index(a) + len(a) for a in names['sponsors'][key] if a in sentence)
            if re.match(r'(?:has |had |is |expressed |expresses |a )?(?:concern|condemn|condamn|conden|criticis|criticiz|warn|accus|deplor|denonc)', sentence[pos:]):
                continue
            recipients = actors - {'rdf', 'rwanda'}
            if key == 'eu' and iso == 'MOZ':
                recipients = actors & {'rdf', 'fadm'}
            if not recipients and MATERIAL.search(clean) and re.search(
                    r'\b(?:this coalition|cette coalition|the paramilitary group|the rebels|the group|ce mouvement)\b', clean):
                recipients = previous_actors - {'rdf', 'rwanda'}
            joint = (iso == 'MOZ' and key == 'rw' and {'fadm', 'rdf'} <= actors
                     and re.search(r'\b(?:operations|operacoes)\b', sentence))
            if recipients and (cue or joint) and key not in result['sponsors']:
                result['sponsors'].append(key)
        previous_actors = actors
    result['denials'] = [k for k in result['sponsors'] if k in negative]
    return result

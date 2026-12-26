const URL_PATH = '/public/data/usa_opinion_polls_v1.json';
let promise = null;
let expiresAt = 0;

// 실패는 '자료 없음'과 다르다. null 로 돌려 화면이 불러오지 못했다고 말하게 한다.
export const loadUsOpinionPolls = () => {
    if (!promise || Date.now() >= expiresAt) {
        expiresAt = Date.now() + 15 * 60 * 1000;
        promise = fetch(URL_PATH, { cache: 'no-cache' })
            .then((response) => (response.ok ? response.json() : null))
            .then((data) => (data?.schema === 'usa_opinion_polls_v1' ? data : null))
            .catch(() => null)
            .then((data) => { if (!data) expiresAt = Date.now() + 60 * 1000; return data; });
    }
    return promise;
};

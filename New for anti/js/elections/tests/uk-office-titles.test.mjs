import assert from 'node:assert/strict';
import test from 'node:test';
import { ukOfficeTitleKo } from '../country-explorer/special/uk-office-titles.js';

test('UK Members API titles read in Korean and unknown titles stay as published', () => {
    assert.equal(ukOfficeTitleKo('Secretary of State for Health and Social Care'), '보건사회복지장관');
    assert.equal(ukOfficeTitleKo('Shadow Secretary of State for Foreign, Commonwealth and Development Affairs'), '그림자 외무·영연방·개발장관');
    assert.equal(ukOfficeTitleKo('Shadow Home Secretary'), '그림자 내무장관');
    assert.equal(ukOfficeTitleKo('Chancellor of the Exchequer'), '재무장관');
    assert.equal(ukOfficeTitleKo('Minister of State (Something New)'), 'Minister of State (Something New)');
    assert.equal(ukOfficeTitleKo('하원의장'), '하원의장');
});

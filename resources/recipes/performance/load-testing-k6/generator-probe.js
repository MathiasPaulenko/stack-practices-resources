import { productList } from './lib/endpoints.js';

const baseUrl = __ENV.BASE_URL || 'http://localhost:4010';
const maxVUs = Number(__ENV.MAX_VUS || '1');

export const options = {
  scenarios: {
    generator_probe: {
      executor: 'constant-arrival-rate',
      rate: 50,
      timeUnit: '1s',
      duration: '5s',
      preAllocatedVUs: maxVUs,
      maxVUs,
    },
  },
};

export default function () {
  productList(baseUrl);
}

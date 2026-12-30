export const cacheTypePolicies = {
  Product: {
    keyFields: ['id'],
  },
  Query: {
    fields: {
      products: {
        keyArgs: ['first', 'locale'],
        merge(_existing = [], incoming) {
          return incoming;
        },
      },
    },
  },
};

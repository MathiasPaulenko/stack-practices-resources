import { makeExecutableSchema } from '@graphql-tools/schema';

export const typeDefs = `
  enum CacheControlScope {
    PUBLIC
    PRIVATE
  }

  directive @cacheControl(
    maxAge: Int
    scope: CacheControlScope!
    inheritMaxAge: Boolean
  ) on FIELD_DEFINITION | OBJECT | INTERFACE | UNION

  type Category @cacheControl(maxAge: 2, scope: PUBLIC) {
    id: ID!
    name: String!
  }

  type Product @cacheControl(maxAge: 2, scope: PUBLIC) {
    id: ID!
    name: String!
    price: Float!
    category: Category!
  }

  type User @cacheControl(maxAge: 0, scope: PRIVATE) {
    id: ID!
    name: String!
    tier: String!
    tenant: String!
    locale: String!
  }

  type LabStats @cacheControl(maxAge: 0, scope: PRIVATE) {
    dbQueries: Int!
    cacheHits: Int!
    cacheMisses: Int!
    dataVersion: Int!
    invalidationMode: String!
    operationCacheMode: String!
  }

  type Query {
    products(first: Int!, locale: String!): [Product!]! @cacheControl(maxAge: 2, scope: PUBLIC)
    viewer: User @cacheControl(maxAge: 0, scope: PRIVATE)
    labStats: LabStats! @cacheControl(maxAge: 0, scope: PRIVATE)
    operationCacheKeys: [String!]! @cacheControl(maxAge: 0, scope: PRIVATE)
  }

  type Mutation {
    updateProductPrice(id: ID!, price: Float!): Product! @cacheControl(maxAge: 0, scope: PRIVATE)
    configureLab(invalidationMode: String!, operationCacheMode: String!, catalogDelayMs: Int): Boolean! @cacheControl(maxAge: 0, scope: PRIVATE)
    resetLab: Boolean! @cacheControl(maxAge: 0, scope: PRIVATE)
    flushLabCache: Boolean! @cacheControl(maxAge: 0, scope: PRIVATE)
  }
`;

export function buildSchema(resolvers) {
  return makeExecutableSchema({ typeDefs, resolvers });
}

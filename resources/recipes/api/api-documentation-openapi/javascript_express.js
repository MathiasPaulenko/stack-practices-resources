const express = require('express');
const path = require('path');

const app = express();
const root = __dirname;

app.use(express.static(root));

app.listen(4173, () => {
  console.log('Fixture server: http://localhost:4173');
  console.log('Swagger UI: http://localhost:4173/renderers/swagger-ui.html?spec=/fixtures/openapi-3.1.yaml');
  console.log('Redoc:      http://localhost:4173/renderers/redoc.html?spec=/fixtures/openapi-3.1.yaml');
  console.log('Scalar:     http://localhost:4173/renderers/scalar.html?spec=/fixtures/openapi-3.1.yaml');
});

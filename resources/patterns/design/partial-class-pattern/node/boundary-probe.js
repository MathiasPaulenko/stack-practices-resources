// Proves what prototype extension does and does not guarantee.

const { Customer } = require('./customer-base');

const lines = [];

lines.push(`before patch require — prototype has isValidEmail: ${typeof Customer.prototype.isValidEmail === 'function'}`);

const customer = new Customer(1, 'Alice', 'alice@example.com');
try {
  customer.describe();
  lines.push('before patch require — describe() call: worked (unexpected)');
} catch (error) {
  lines.push(`before patch require — describe() throws ${error.constructor.name}: ${error.message}`);
}

require('./customer-custom');

lines.push(`after patch require — prototype has isValidEmail: ${typeof Customer.prototype.isValidEmail === 'function'}`);
lines.push(`after patch require — describe(): ${customer.describe()}`);
lines.push('one prototype object mutated at runtime; nothing checked the shape at load time');

console.log(lines.join('\n'));

// customer-custom.js — hand-written patch module.
// Requiring this module mutates the scaffolded prototype in place.

const { Customer } = require('./customer-base');

Customer.prototype.isValidEmail = function () {
  return typeof this.email === 'string' && this.email.includes('@');
};

Customer.prototype.getDisplayName = function () {
  return `${this.name} <${this.email}>`;
};

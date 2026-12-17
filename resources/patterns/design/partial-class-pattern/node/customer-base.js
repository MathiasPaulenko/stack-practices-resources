// customer-base.js — scaffolded class, regenerated on schema changes.
// The generated describe() already calls methods that do not exist yet.
// In JavaScript that is legal at definition time; the failure surfaces
// at call time if the prototype was never extended.

class Customer {
  constructor(id, name, email) {
    this.id = id;
    this.name = name;
    this.email = email;
  }

  describe() {
    const validity = this.isValidEmail() ? 'valid' : 'invalid';
    return `${this.getDisplayName()} (${validity})`;
  }
}

module.exports = { Customer };

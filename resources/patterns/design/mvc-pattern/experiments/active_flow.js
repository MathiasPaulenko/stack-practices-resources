class UserModel {
  constructor(name, email) {
    this.name = name;
    this.email = email;
    this.subscribers = [];
  }

  subscribe(callback) {
    this.subscribers.push(callback);
  }

  rename(rawName) {
    this.name = rawName.trim().replace(/\s+/g, " ");
    console.log(`model.change: ${this.name}`);
    console.log(`model.notify: ${this.subscribers.length} subscribers`);
    this.subscribers.forEach((callback) => callback(this));
  }
}

class HeaderView {
  render(user) {
    console.log(`header.render: ${user.name}`);
  }
}

class ProfileView {
  render(user) {
    console.log(`profile.render: ${user.name} <${user.email}>`);
  }
}

class UserController {
  constructor(model) {
    this.model = model;
  }

  renameUser(rawName) {
    console.log("controller.update");
    this.model.rename(rawName);
  }
}

const model = new UserModel("Alice", "alice@example.com");
const header = new HeaderView();
const profile = new ProfileView();
model.subscribe((user) => header.render(user));
model.subscribe((user) => profile.render(user));

const controller = new UserController(model);
controller.renameUser("  Alicia   ");

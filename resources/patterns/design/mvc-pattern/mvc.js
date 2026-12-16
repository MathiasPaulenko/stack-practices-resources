class UserModel {
  constructor(name, email) {
    this.name = UserModel.cleanName(name);
    this.email = email;
    this.subscribers = [];
  }

  subscribe(callback) {
    this.subscribers.push(callback);
  }

  rename(rawName) {
    this.name = UserModel.cleanName(rawName);
    this.subscribers.forEach((callback) => callback(this));
  }

  static cleanName(rawName) {
    const cleaned = rawName.trim().replace(/\s+/g, " ");
    if (!cleaned) {
      throw new Error("display name is required");
    }
    return cleaned;
  }
}

class HeaderView {
  render(user) {
    console.log(`header: ${user.name}`);
  }
}

class ProfileView {
  render(user) {
    console.log(`profile: ${user.name} <${user.email}>`);
  }
}

class UserController {
  constructor(model) {
    this.model = model;
  }

  renameUser(rawName) {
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

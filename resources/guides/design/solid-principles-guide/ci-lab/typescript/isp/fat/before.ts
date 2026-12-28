/** Fat interface, before the change: three methods, three implementers. */
export interface Worker {
  work(): string;
  eat(): string;
  attendMeeting(): string;
}

export class HumanWorker implements Worker {
  work(): string {
    return "working";
  }
  eat(): string {
    return "eating";
  }
  attendMeeting(): string {
    return "meeting";
  }
}

export class RobotWorker implements Worker {
  work(): string {
    return "working";
  }
  eat(): string {
    throw new Error("robots do not eat");
  }
  attendMeeting(): string {
    throw new Error("robots do not meet");
  }
}

export class ContractorWorker implements Worker {
  work(): string {
    return "working";
  }
  eat(): string {
    return "eating";
  }
  attendMeeting(): string {
    throw new Error("contractors skip internal meetings");
  }
}

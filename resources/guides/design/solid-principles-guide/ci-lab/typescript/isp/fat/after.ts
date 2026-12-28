/**
 * The change: the interface gains takeVacation. Every implementer now
 * fails to compile — including the robot and the contractor, for whom
 * the method can never mean anything. Count the errors.
 */
export interface Worker {
  work(): string;
  eat(): string;
  attendMeeting(): string;
  takeVacation(days: number): string;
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

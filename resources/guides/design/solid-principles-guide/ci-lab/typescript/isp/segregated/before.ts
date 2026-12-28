/** Segregated interfaces, before the change. */
export interface Workable {
  work(): string;
}

export interface Eatable {
  eat(): string;
}

export interface MeetingAttendee {
  attendMeeting(): string;
}

export class HumanWorker implements Workable, Eatable, MeetingAttendee {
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

export class RobotWorker implements Workable {
  work(): string {
    return "working";
  }
}

export class ContractorWorker implements Workable, Eatable {
  work(): string {
    return "working";
  }
  eat(): string {
    return "eating";
  }
}

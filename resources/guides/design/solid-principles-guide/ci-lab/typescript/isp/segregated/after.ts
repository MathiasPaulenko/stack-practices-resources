/**
 * The same capability arrives as a new interface. Nobody who cannot
 * take vacation is forced to say so — zero existing code breaks.
 */
export interface Workable {
  work(): string;
}

export interface Eatable {
  eat(): string;
}

export interface MeetingAttendee {
  attendMeeting(): string;
}

export interface Vacationable {
  takeVacation(days: number): string;
}

export class HumanWorker implements Workable, Eatable, MeetingAttendee, Vacationable {
  work(): string {
    return "working";
  }
  eat(): string {
    return "eating";
  }
  attendMeeting(): string {
    return "meeting";
  }
  takeVacation(days: number): string {
    return `off for ${days}d`;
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

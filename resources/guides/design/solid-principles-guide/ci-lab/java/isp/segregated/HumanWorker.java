public class HumanWorker implements Workable, Eatable, MeetingAttendee, Vacationable {
    @Override
    public String work() {
        return "working";
    }

    @Override
    public String eat() {
        return "eating";
    }

    @Override
    public String attendMeeting() {
        return "meeting";
    }

    @Override
    public String takeVacation(int days) {
        return "off for " + days + "d";
    }
}

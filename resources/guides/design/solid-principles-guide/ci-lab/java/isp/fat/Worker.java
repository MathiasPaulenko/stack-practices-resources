/** The change: the interface gains takeVacation. Every implementer now
 * fails to compile — including the robot and the contractor, for whom
 * the method can never mean anything. Count the errors. */
public interface Worker {
    String work();
    String eat();
    String attendMeeting();
    String takeVacation(int days);
}

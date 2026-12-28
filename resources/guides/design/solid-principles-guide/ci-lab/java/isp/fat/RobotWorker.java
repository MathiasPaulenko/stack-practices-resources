public class RobotWorker implements Worker {
    @Override
    public String work() {
        return "working";
    }

    @Override
    public String eat() {
        throw new UnsupportedOperationException("robots do not eat");
    }

    @Override
    public String attendMeeting() {
        throw new UnsupportedOperationException("robots do not meet");
    }
}

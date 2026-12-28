public class HumanWorker implements Worker {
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
}

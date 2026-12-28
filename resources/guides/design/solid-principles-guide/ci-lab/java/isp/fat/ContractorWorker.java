public class ContractorWorker implements Worker {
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
        throw new UnsupportedOperationException("contractors skip internal meetings");
    }
}

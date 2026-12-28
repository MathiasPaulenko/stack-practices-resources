public class ContractorWorker implements Workable, Eatable {
    @Override
    public String work() {
        return "working";
    }

    @Override
    public String eat() {
        return "eating";
    }
}

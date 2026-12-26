using Bytex.Core.Model.Data;
using Bytex.Core.Model.Identifiers;
using Bytex.Core.Plugins;
using Bytex.Core.Trading;
using Microsoft.Extensions.Logging;

namespace BarObserverPlugin;

public sealed class ObserverPlugin : IPlugin
{
    public string Id => "observer";
    public string Version => "1";
    public void Register(IPluginRegistry registry) { }
}

public sealed record BarObserverConfig : StrategyConfig
{
    public required MarketKey MarketKey { get; init; }
    public required CandleSeries CandleSeries { get; init; }
}

public sealed class BarObserver(BarObserverConfig config) : Strategy<BarObserverConfig>(config)
{
    private QuoteTick? _quote;
    private long _quotes;

    protected override void OnStart()
    {
        SubscribeBars(Config.CandleSeries);
        SubscribeQuoteTicks(Config.MarketKey);
    }

    protected override void OnQuoteTick(QuoteTick tick)
    {
        _quote = tick;
        _quotes++;
    }

    protected override void OnBar(Bar b) =>
        Log.LogInformation("Bar {Ts} O {O} H {H} L {L} C {C} V {V} | quote {Bid}/{Ask} at {QTs}, {N} quotes so far",
            b.EventTime.Value, b.Open, b.High, b.Low, b.Close, b.Volume, _quote?.Bid, _quote?.Ask, _quote?.EventTime.Value, _quotes);
}

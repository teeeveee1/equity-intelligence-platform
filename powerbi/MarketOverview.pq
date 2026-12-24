// Power Query M source for the prepared database-level dataset.
// Set the ProjectRoot parameter to the local repository folder, then refresh.
let
    ProjectRoot = "D:\\Equity-Intelligence-Platform",
    Source = Csv.Document(
        File.Contents(ProjectRoot & "\\data\\processed\\bi\\market_overview.csv"),
        [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]
    ),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Types = Table.TransformColumnTypes(Headers, {
        {"trade_date", type date}, {"security_count", Int64.Type},
        {"total_volume", Int64.Type}, {"total_turnover", type number},
        {"equal_weight_return", type number}, {"cross_section_return_dispersion", type number},
        {"advancers", Int64.Type}, {"decliners", Int64.Type}, {"unchanged", Int64.Type}
    })
in
    Types

from dataclasses import dataclass, field


@dataclass
class FetchLog:
    file_name: str = ""
    file_path: str = ""
    line_number: int = -1
    parent_function_name: str = ""
    call_arguments: list[str] = field(default_factory=list)
    expected_props: list[str] = field(default_factory=list)
    response_message: str = ""
    response_props: list[str] = field(default_factory=list)
    endpoint: str = ""
    unresolved_parameters: list[str] = field(default_factory=list)

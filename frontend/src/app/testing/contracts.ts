// Nạp fixture hợp đồng do worker-3 (P0-C) phát hành tại contracts/<area>/<op>.json.
// Mỗi tệp có khóa contract, kind ("http"/"internal"), version, status, source,
// responses[{name,status,headers,body}] cho kind http hoặc examples[{name,value}]
// cho kind internal.

export interface ContractResponse {
  name: string;
  status: number;
  headers?: Record<string, string>;
  body: unknown;
}

export interface ContractExample {
  name: string;
  value: unknown;
}

export interface HttpContract {
  contract: string;
  kind: "http";
  version: string;
  status: string;
  source: string[];
  request?: unknown;
  responses: ContractResponse[];
}

export interface InternalContract {
  contract: string;
  kind: "internal";
  version: string;
  status: string;
  source: string[];
  examples: ContractExample[];
}

export type Contract = HttpContract | InternalContract;

// Vite/Vitest nạp tĩnh toàn bộ JSON dưới ../contracts qua alias @contracts.
// Thư mục có thể chưa tồn tại trên nhánh này; glob trả rỗng khi đó.
const contractModules = import.meta.glob<Contract>("@contracts/**/*.json", {
  eager: true,
  import: "default",
});

const contractsByName = new Map<string, Contract>();
for (const contract of Object.values(contractModules)) {
  contractsByName.set(contract.contract, contract);
}

// Cho phép test hoặc công cụ ghép nạp fixture từ nguồn khác (fixture giả tạm).
export function registerContract(contract: Contract): void {
  contractsByName.set(contract.contract, contract);
}

export function getContract(contractName: string): Contract {
  const contract = contractsByName.get(contractName);
  if (!contract) {
    throw new Error("Không tìm thấy hợp đồng: " + contractName);
  }
  return contract;
}

// Lấy response theo contract và name, ví dụ loadFixture("auth.login", "success").
export function loadFixture(contractName: string, responseName: string): ContractResponse {
  const contract = getContract(contractName);
  if (contract.kind !== "http") {
    throw new Error("Hợp đồng " + contractName + " là internal, dùng loadExample.");
  }
  const response = contract.responses.find((item) => item.name === responseName);
  if (!response) {
    throw new Error("Hợp đồng " + contractName + " không có response: " + responseName);
  }
  return response;
}

export function loadExample(contractName: string, exampleName: string): unknown {
  const contract = getContract(contractName);
  if (contract.kind !== "internal") {
    throw new Error("Hợp đồng " + contractName + " là http, dùng loadFixture.");
  }
  const example = contract.examples.find((item) => item.name === exampleName);
  if (!example) {
    throw new Error("Hợp đồng " + contractName + " không có example: " + exampleName);
  }
  return example.value;
}

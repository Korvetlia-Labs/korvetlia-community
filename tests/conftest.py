# SPDX-License-Identifier: MIT
import pytest

from core.repositories.database import Database
from core.services import (
    AuditService,
    AuthService,
    CatalogService,
    ContractService,
    CrmService,
    DashboardService,
    DocumentService,
    FinanceService,
    ImportExportService,
    LibraryService,
    OrganizationService,
    PriceTableService,
    ProjectService,
    ProposalService,
    PurchaseService,
    SalesService,
)


class Env:
    def __init__(self):
        self.db = Database(":memory:")
        self.finance = FinanceService(self.db)
        self.catalog = CatalogService(self.db)
        self.crm = CrmService(self.db)
        self.sales = SalesService(self.db, self.catalog, finance=self.finance)
        self.dashboard = DashboardService(self.db, self.finance)
        self.library = LibraryService(self.db)
        self.import_export = ImportExportService(self.db)
        self.contracts = ContractService(self.db)
        self.projects = ProjectService(self.db)
        self.purchases = PurchaseService(self.db, self.catalog, finance=self.finance)
        self.price_tables = PriceTableService(self.db)
        self.proposals = ProposalService(self.db, self.sales, self.price_tables)
        self.documents = DocumentService(self.db)
        self.auth = AuthService(self.db)
        self.organization = OrganizationService(self.db)
        self.audit = AuditService(self.db)
        self.account = self.finance.list_accounts()[0]["id"]


@pytest.fixture()
def env():
    return Env()

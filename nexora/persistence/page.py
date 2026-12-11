from dataclasses import dataclass


@dataclass(frozen=True)
class Page[M]:
    """One page of a listing, with the total of rows that meet its criteria.

    Args:
        items: The models of the page.
        page: The page number, starting at 1.
        page_size: The page size.
        total: The number of models that meet the criteria, in every page.
    """

    items: list[M]
    page: int
    page_size: int
    total: int

    @property
    def has_next(self) -> bool:
        """Whether a page after this one exists."""
        return self.page < self.total_pages

    @property
    def total_pages(self) -> int:
        """The number of pages: the total divided by the page size, rounded up."""
        return -(-self.total // self.page_size)

"""Types and field sets that the server shares."""

from typing import Literal, TypeAlias

PaperId: TypeAlias = str
AuthorId: TypeAlias = str
Fields: TypeAlias = list[str]

# Common field sets for API requests
BASIC_PAPER_FIELDS: list[str] = [
    "paperId",
    "title",
    "abstract",
    "year",
    "authors",
    "venue",
    "publicationTypes",
    "citationCount",
    "influentialCitationCount",
]

DETAILED_PAPER_FIELDS: list[str] = [
    *BASIC_PAPER_FIELDS,
    "externalIds",
    "url",
    "publicationDate",
    "referenceCount",
    "fieldsOfStudy",
]

AUTHOR_FIELDS: list[str] = [
    "authorId",
    "name",
    "affiliations",
    "paperCount",
]

CITATION_FIELDS: list[str] = [
    "paperId",
    "title",
    "year",
    "authors",
    "venue",
    "citationCount",
    "isInfluential",
]


# The API finds no papers for any other value, and does not say why.
PublicationType = Literal[
    "Review",
    "JournalArticle",
    "CaseReport",
    "ClinicalTrial",
    "Conference",
    "Dataset",
    "Editorial",
    "LettersAndComments",
    "MetaAnalysis",
    "News",
    "Study",
    "Book",
    "BookSection",
]
FieldOfStudy = Literal[
    "Computer Science",
    "Medicine",
    "Chemistry",
    "Biology",
    "Materials Science",
    "Physics",
    "Geology",
    "Psychology",
    "Art",
    "History",
    "Geography",
    "Sociology",
    "Business",
    "Political Science",
    "Economics",
    "Philosophy",
    "Mathematics",
    "Engineering",
    "Environmental Science",
    "Agricultural and Food Sciences",
    "Education",
    "Law",
    "Linguistics",
]

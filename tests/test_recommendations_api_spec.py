"""Tests for Semantic Scholar Recommendations API specification compliance."""

from core.exceptions import APIError
from semantic_scholar_mcp.models import Author, Paper


class TestRecommendationsAPISpec:
    """Test compliance with Semantic Scholar Recommendations API specifications."""

    def test_paper_recommendations_response_format(self):
        """Test Paper Recommendations response format."""
        # Based on Paper Recommendations definition in API spec
        recommendations_data = {
            "recommendedPapers": [
                {
                    "paperId": "649def34f8be52c8b66281af98ae884c09aef38b",
                    "title": "Construction of the Literature Graph in Semantic Scholar",
                    "abstract": (
                        "We describe a deployed scalable system for organizing "
                        "published scientific literature into a heterogeneous graph."
                    ),
                    "year": 2020,
                    "venue": (
                        "Annual Meeting of the Association for "
                        "Computational Linguistics"
                    ),
                    "authors": [
                        {
                            "authorId": "1741101",
                            "name": "Oren Etzioni",
                        }
                    ],
                    "citationCount": 453,
                    "referenceCount": 59,
                    "influentialCitationCount": 90,
                    "fieldsOfStudy": ["Computer Science"],
                    "publicationTypes": ["JournalArticle"],
                    "isOpenAccess": True,
                    "url": "https://www.semanticscholar.org/paper/649def34f8be52c8b66281af98ae884c09aef38b",
                }
            ]
        }

        # Test the response structure
        assert "recommendedPapers" in recommendations_data
        assert isinstance(recommendations_data["recommendedPapers"], list)
        assert len(recommendations_data["recommendedPapers"]) == 1

        # Test each recommended paper
        recommended_paper = recommendations_data["recommendedPapers"][0]
        paper = Paper(**recommended_paper)

        # Verify all fields are properly parsed
        assert paper.paper_id == "649def34f8be52c8b66281af98ae884c09aef38b"
        assert paper.title == "Construction of the Literature Graph in Semantic Scholar"
        assert paper.year == 2020
        assert paper.citation_count == 453
        assert paper.reference_count == 59
        assert paper.influential_citation_count == 90
        assert paper.is_open_access is True
        assert len(paper.authors) == 1
        assert paper.authors[0].name == "Oren Etzioni"

    def test_recommendation_fields_parameter(self):
        """Test recommendations with fields parameter."""
        # Test minimal fields response
        minimal_recommendation = {
            "paperId": "649def34f8be52c8b66281af98ae884c09aef38b",
            "title": "Construction of the Literature Graph in Semantic Scholar",
        }

        paper = Paper(**minimal_recommendation)
        assert paper.paper_id == "649def34f8be52c8b66281af98ae884c09aef38b"
        assert paper.title == "Construction of the Literature Graph in Semantic Scholar"

        # Test extended fields response
        extended_recommendation = {
            "paperId": "649def34f8be52c8b66281af98ae884c09aef38b",
            "title": "Construction of the Literature Graph in Semantic Scholar",
            "url": "https://www.semanticscholar.org/paper/649def34f8be52c8b66281af98ae884c09aef38b",
            "year": 2020,
            "authors": [
                {
                    "authorId": "1741101",
                    "name": "Oren Etzioni",
                    "url": "https://www.semanticscholar.org/author/1741101",
                }
            ],
            "abstract": "We describe a deployed scalable system...",
            "venue": "ACL",
            "publicationVenue": {
                "id": "1e33b3be-b2ab-46e9-96e8-d4eb4bad6e44",
                "name": (
                    "Annual Meeting of the Association for Computational Linguistics"
                ),
                "type": "conference",
            },
            "fieldsOfStudy": ["Computer Science"],
            "citationCount": 453,
            "referenceCount": 59,
            "influentialCitationCount": 90,
            "isOpenAccess": True,
            "openAccessPdf": {
                "url": "https://www.aclweb.org/anthology/2020.acl-main.447.pdf",
                "status": "HYBRID",
            },
        }

        paper = Paper(**extended_recommendation)
        assert paper.paper_id == "649def34f8be52c8b66281af98ae884c09aef38b"
        assert (
            paper.url
            == "https://www.semanticscholar.org/paper/649def34f8be52c8b66281af98ae884c09aef38b"
        )
        assert (
            paper.publication_venue.name
            == "Annual Meeting of the Association for Computational Linguistics"
        )
        assert paper.open_access_pdf.status == "HYBRID"

    def test_recommendations_api_error_formats(self):
        """Test recommendations API error response formats."""
        # Test Error400 format
        error_400_data = {"error": "Invalid paper ID format in positivePaperIds"}

        error_400 = APIError(message=error_400_data["error"], status_code=400)
        assert error_400.message == "Invalid paper ID format in positivePaperIds"
        assert error_400.details.get("status_code") == 400

        # Test Error404 format
        error_404_data = {"error": "One or more input papers not found"}

        error_404 = APIError(message=error_404_data["error"], status_code=404)
        assert error_404.message == "One or more input papers not found"
        assert error_404.details.get("status_code") == 404

    def test_recommendations_basepaper_model(self):
        """Test BasePaper model used in recommendations."""
        # Based on BasePaper definition in recommendations API spec
        base_paper_data = {
            "paperId": "649def34f8be52c8b66281af98ae884c09aef38b",
            "title": "Construction of the Literature Graph in Semantic Scholar",
            "abstract": "We describe a deployed scalable system...",
            "year": 2020,
            "venue": "ACL",
            "authors": [
                {
                    "authorId": "1741101",
                    "name": "Oren Etzioni",
                }
            ],
            "externalIds": {
                "DOI": "10.18653/V1/2020.ACL-MAIN.447",
                "ACL": "2020.acl-main.447",
            },
            "url": "https://www.semanticscholar.org/paper/649def34f8be52c8b66281af98ae884c09aef38b",
            "referenceCount": 59,
            "citationCount": 453,
            "influentialCitationCount": 90,
            "isOpenAccess": True,
            "fieldsOfStudy": ["Computer Science"],
            "publicationTypes": ["JournalArticle"],
            "publicationDate": "2020-07-01",
            "journal": {
                "name": (
                    "Annual Meeting of the Association for Computational Linguistics"
                ),
                "volume": "2020",
            },
        }

        paper = Paper(**base_paper_data)

        # Verify all BasePaper fields are supported
        assert paper.paper_id == "649def34f8be52c8b66281af98ae884c09aef38b"
        assert paper.title == "Construction of the Literature Graph in Semantic Scholar"
        assert paper.abstract == "We describe a deployed scalable system..."
        assert paper.year == 2020
        assert paper.venue == "ACL"
        assert len(paper.authors) == 1
        assert paper.authors[0].name == "Oren Etzioni"
        assert paper.external_ids["DOI"] == "10.18653/V1/2020.ACL-MAIN.447"
        assert paper.citation_count == 453
        assert paper.reference_count == 59
        assert paper.influential_citation_count == 90
        assert paper.is_open_access is True
        assert paper.fields_of_study == ["Computer Science"]
        assert (
            paper.journal["name"]
            == "Annual Meeting of the Association for Computational Linguistics"
        )

    def test_recommendations_authorinfo_model(self):
        """Test AuthorInfo model used in recommendations."""
        # Based on AuthorInfo definition in recommendations API spec
        author_info_data = {
            "authorId": "1741101",
            "name": "Oren Etzioni",
            "url": "https://www.semanticscholar.org/author/1741101",
            "affiliations": ["Allen Institute for AI"],
            "homepage": "https://allenai.org/",
        }

        author = Author(**author_info_data)

        # Verify all AuthorInfo fields are supported
        assert author.author_id == "1741101"
        assert author.name == "Oren Etzioni"
        assert author.homepage == "https://allenai.org/"
        assert author.affiliations == ["Allen Institute for AI"]

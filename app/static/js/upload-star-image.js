// ==================================
// IMAGE PREVIEW
// ==================================

const imageInput = document.getElementById('starImage');
const preview = document.getElementById('imagePreview');
const previewContainer = document.getElementById('imagePreviewContainer');

let previewUrl = null;

imageInput.addEventListener('change', function () {
    const file = this.files[0];

    // Clear the previous preview URL
    if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
        previewUrl = null;
    }

    if (!file) {
        preview.src = '';
        previewContainer.style.display = 'none';
        updateSubmitButton();
        return;
    }

    // Determine whether the selected file is FITS.
    const extension = file.name.split('.').pop().toLowerCase();
    const isFits = ['fits', 'fit'].includes(extension);

    // Validate image type.
    if (!isFits && !file.type.startsWith('image/')) {
        alert('Please select a valid image or FITS file.');
        this.value = '';
        preview.src = '';
        previewContainer.style.display = 'none';
        updateSubmitButton();
        return;
    }

    // Limit image size to 10 MB.
    const maxFileSize = 10 * 1024 * 1024;

    if (file.size > maxFileSize) {
        alert('Files must be 10 MB or smaller.');
        this.value = '';
        preview.src = '';
        previewContainer.style.display = 'none';
        updateSubmitButton();
        return;
    }

    // FITS files cannot be displayed by the browser as ordinary images.
    if (isFits) {
        preview.src = '';
        preview.style.display = 'none';
    } else {
        previewUrl = URL.createObjectURL(file);
        preview.src = previewUrl;
        preview.style.display = 'block';
    }

    document.getElementById('imageFileName').textContent = file.name;
    document.getElementById('imageFileSize').textContent =
        (file.size / (1024 * 1024)).toFixed(2) + ' MB';

    previewContainer.style.display = 'block';

    updateSubmitButton();
});

// Remove selected image
document.getElementById('removeImage').addEventListener('click', function () {
    imageInput.value = '';

    if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
        previewUrl = null;
    }

    preview.src = '';
    previewContainer.style.display = 'none';

    updateSubmitButton();
});

// ==================================
// SELECTED STAR INFORMATION
// ==================================

const starSelection = document.getElementById('starSelection');
const selectedStarInfo = document.getElementById('selectedStarInfo');

starSelection.addEventListener('change', function () {
    const option = this.options[this.selectedIndex];

    if (!this.value) {
        selectedStarInfo.style.display = 'none';
        return;
    }

    document.getElementById('selectedStarName').textContent =
        option.dataset.name || option.textContent;

    document.getElementById('selectedStarHyg').textContent =
        option.dataset.hyg || 'N/A';

    document.getElementById('selectedStarRA').textContent =
        option.dataset.ra || 'N/A';

    document.getElementById('selectedStarDec').textContent =
        option.dataset.dec || 'N/A';

    document.getElementById('selectedStarMagnitude').textContent =
        option.dataset.magnitude || 'N/A';

    document.getElementById('selectedStarClass').textContent =
        option.dataset.class || 'N/A';

    selectedStarInfo.style.display = 'block';
});

// ==================================
// FORM VALIDATION
// ==================================

const submitButton = document.getElementById('submitImage');

function updateSubmitButton() {
    const hasStar = starSelection.value !== '';
    const hasImage = imageInput.files.length > 0;

    submitButton.disabled = !(hasStar && hasImage);
}

// Check whenever the selected star changes
starSelection.addEventListener('change', updateSubmitButton);

// Check whenever the selected image changes
imageInput.addEventListener('change', updateSubmitButton);

// Set the initial button state
updateSubmitButton();

// ==================================
// DRAG AND DROP IMAGE UPLOAD
// ==================================

const imageDropZone = document.getElementById('imageDropZone');

// Prevent the browser from opening the dropped file
imageDropZone.addEventListener('dragover', function (event) {
    event.preventDefault();
    imageDropZone.classList.add('border-primary');
});

imageDropZone.addEventListener('dragleave', function () {
    imageDropZone.classList.remove('border-primary');
});

imageDropZone.addEventListener('drop', function (event) {
    event.preventDefault();
    imageDropZone.classList.remove('border-primary');

    const files = event.dataTransfer.files;

    if (files.length > 0) {
        const file = files[0];
        const extension = file.name.split('.').pop().toLowerCase();
        const isFits = ['fits', 'fit'].includes(extension);

        if (isFits || file.type.startsWith('image/')) {
            imageInput.files = files;
            imageInput.dispatchEvent(new Event('change'));
        }
    }
});

// ==================================
// STAR SEARCH INTERFACE
// ==================================

const starSearch = document.getElementById('starSearch');
const starSearchResults = document.getElementById('starSearchResults');
const starSearchStatus = document.getElementById('starSearchStatus');

let searchTimeout = null;
let activeSearchController = null;

starSearch.addEventListener('input', function () {
    const searchTerm = this.value.trim();

    // Clear the previous star selection when starting a new search
    starSelection.innerHTML =
        '<option value="">Search and select a star...</option>';

    selectedStarInfo.style.display = 'none';

    // Hide previous search results
    starSearchResults.innerHTML = '';
    starSearchResults.style.display = 'none';

    // Cancel the previous search timer
    clearTimeout(searchTimeout);

    // Cancel any search request currently in progress
    if (activeSearchController) {
        activeSearchController.abort();
        activeSearchController = null;
    }

    // Require at least two characters
    if (searchTerm.length < 2) {
        starSearchStatus.textContent =
            'Enter at least two characters to search the catalog.';

        updateSubmitButton();
        return;
    }

    starSearchStatus.textContent = 'Searching the star catalog...';

    updateSubmitButton();

    // Wait 300 milliseconds before searching
    searchTimeout = setTimeout(async function () {
        activeSearchController = new AbortController();

        try {
            const response = await fetch(
                `/api/stars/search?q=${encodeURIComponent(searchTerm)}`,
                { signal: activeSearchController.signal }
            );

            if (!response.ok) {
                throw new Error('Star search request failed.');
            }

            const data = await response.json();

            // Ignore results from an outdated search.
            if (searchTerm !== starSearch.value.trim()) {
                return;
            }

            displayStarSearchResults(data.stars);

        } catch (error) {
            if (error.name === 'AbortError') {
                return;
            }

            console.error('Star search error:', error);

            starSearchStatus.textContent =
                'Unable to search the star catalog. Please try again.';
        }
    }, 300);
});

// ==================================
// DISPLAY STAR SEARCH RESULTS
// ==================================

function displayStarSearchResults(stars) {
    starSearchResults.innerHTML = '';
    starSearchResults.style.display = 'block';

    if (stars.length === 0) {
        starSearchStatus.textContent = 'No matching stars found.';
        return;
    }

    starSearchStatus.textContent =
        `${stars.length} matching star(s) found.`;

    stars.forEach(function (star) {
        const button = document.createElement('button');

        button.type = 'button';
        button.className = 'list-group-item list-group-item-action';

        button.textContent =
            `${star.name || 'Unnamed Star'} (HYG ID: ${star.hyg_id})`;

        button.addEventListener('click', function () {
            // Create the selected-star option
            const option = document.createElement('option');

            option.value = star.star_id;
            option.textContent =
                `${star.name || 'Unnamed Star'} (HYG ID: ${star.hyg_id})`;

            option.dataset.name = star.name || 'Unnamed Star';
            option.dataset.hyg = star.hyg_id ?? '';
            option.dataset.ra = star.right_ascension ?? '';
            option.dataset.dec = star.declination ?? '';
            option.dataset.magnitude = star.apparent_magnitude ?? '';
            option.dataset.class = star.class_code ?? '';

            starSelection.innerHTML = '';
            starSelection.appendChild(option);
            starSelection.value = String(star.star_id);

            // Trigger the existing selected-star display
            starSelection.dispatchEvent(new Event('change'));

            // Update the search interface
            starSearch.value = '';
            starSearchResults.innerHTML = '';
            starSearchResults.style.display = 'none';

            starSearchStatus.textContent =
                'Star selected successfully.';

            updateSubmitButton();
        });

        starSearchResults.appendChild(button);
    });
}

// ==================================
// IMAGE UPLOAD SUBMISSION
// ==================================

const uploadStatus = document.getElementById('uploadStatus');
const uploadStatusMessage = document.getElementById('uploadStatusMessage');

submitButton.addEventListener('click', async function () {
    // Build the upload data
    const formData = new FormData();

    formData.append('image', imageInput.files[0]);
    formData.append('star_id', starSelection.value);
    formData.append('center_ra', document.getElementById('centerRA').value);
    formData.append('center_dec', document.getElementById('centerDec').value);
    formData.append('field_of_view', document.getElementById('fieldOfView').value);

    // Show upload status
    uploadStatus.style.display = 'block';
    uploadStatusMessage.className = 'alert alert-info mb-0';
    uploadStatusMessage.textContent = 'Uploading image and identifying stars...';

    // Prevent duplicate submissions
    submitButton.disabled = true;

    try {
        const response = await fetch('/api/stars/upload', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || 'Image upload failed.');
        }

        uploadStatusMessage.className = 'alert alert-success mb-0';
        uploadStatusMessage.textContent =
            `Image uploaded successfully! Image ID: ${data.image_id}`;

        console.log('Upload result:', data);
        showIdentification(data.identification);

    } catch (error) {
        console.error('Image upload error:', error);

        uploadStatusMessage.className = 'alert alert-danger mb-0';
        uploadStatusMessage.textContent = error.message;

    } finally {
        updateSubmitButton();
    }
});

// ==================================
// IDENTIFICATION RESULTS
// ==================================

function showIdentification(result) {
    const resultsCard = document.getElementById('identificationResults');
    const noResults = document.getElementById('noIdentificationResults');

    if (!result || result.status !== 'solved' || !result.stars || result.stars.length === 0) {
        resultsCard.style.display = 'none';
        noResults.style.display = 'block';
        noResults.textContent = '';
        const message = document.createElement('p');
        message.textContent = (result && result.message) || 'No stars could be identified in this image.';
        noResults.appendChild(message);
        return;
    }

    noResults.style.display = 'none';
    resultsCard.style.display = 'block';

    // Brightest identified star
    const top = result.stars[0];
    const percent = Math.round(top.confidence * 100);
    document.getElementById('resultStarName').textContent = top.name || `HYG ${top.hyg_id}`;
    document.getElementById('resultStarHyg').textContent = top.hyg_id ?? 'N/A';
    document.getElementById('resultConfidenceBadge').textContent =
        `${result.identified} of ${result.detections} stars identified`;
    const bar = document.getElementById('resultConfidenceBar');
    bar.style.width = `${percent}%`;
    bar.setAttribute('aria-valuenow', percent);
    bar.textContent = `${percent}% confidence`;
    document.getElementById('resultStarLink').href = `/stars/${top.star_id}`;

    // Table of the brightest identified stars
    const container = document.getElementById('matchingReferenceImages');
    container.textContent = '';
    const summary = document.createElement('p');
    summary.className = 'col-12 small text-muted';
    const s = result.solution;
    summary.textContent =
        `Solved image center: RA ${s.center_ra.toFixed(3)}°, Dec ${s.center_dec.toFixed(3)}°, ` +
        `rotation ${s.rotation_deg.toFixed(1)}°, field of view ${s.fov_deg.toFixed(2)}° ` +
        `(fit error ${result.fit_error_px} px, ${result.model})`;
    container.appendChild(summary);

    // Show comparison with previous successful uploads of this same star.
    const comparison = result.reference_comparison;
    const comparisonNote = document.createElement('p');
    comparisonNote.className = 'col-12 small';

    if (comparison && comparison.status === 'compared') {
        comparisonNote.classList.add('text-muted');
        comparisonNote.textContent =
            `Compared against ${comparison.compared_images} previous successful upload(s) of this star. ` +
            `Closest visual-profile similarity: ${comparison.best_similarity_percent}%. ` +
            'This is supporting image evidence, not an identity probability.';
    } else if (comparison && comparison.status === 'no_reference_images') {
        comparisonNote.classList.add('text-muted');
        comparisonNote.textContent =
            'No previous successful uploads of this star are available for visual comparison yet.';
    } else if (comparison) {
        comparisonNote.classList.add('text-warning');
        comparisonNote.textContent =
            comparison.message || 'The star was identified, but visual reference comparison was unavailable.';
    }

    if (comparison) {
        container.appendChild(comparisonNote);
    }

    const wrapper = document.createElement('div');
    wrapper.className = 'col-12 table-responsive';
    const table = document.createElement('table');
    table.className = 'table table-sm';
    const head = table.createTHead().insertRow();
    ['Star', 'Magnitude', 'Position (x, y)', 'Confidence'].forEach(label => {
        const th = document.createElement('th');
        th.textContent = label;
        head.appendChild(th);
    });
    const body = table.createTBody();
    result.stars.forEach(star => {
        const row = body.insertRow();
        const link = document.createElement('a');
        link.href = `/stars/${star.star_id}`;
        link.textContent = star.name || `HYG ${star.hyg_id}`;
        row.insertCell().appendChild(link);
        row.insertCell().textContent = star.magnitude.toFixed(2);
        row.insertCell().textContent = `${Math.round(star.x)}, ${Math.round(star.y)}`;
        row.insertCell().textContent = `${Math.round(star.confidence * 100)}%`;
    });
    wrapper.appendChild(table);
    container.appendChild(wrapper);
}

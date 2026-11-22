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

    // Validate image type
    if (!file.type.startsWith('image/')) {
        alert('Please select a valid image file.');
        this.value = '';
        preview.src = '';
        previewContainer.style.display = 'none';
        updateSubmitButton();
        return;
    }

    // Limit image size to 10 MB
    const maxFileSize = 10 * 1024 * 1024;

    if (file.size > maxFileSize) {
        alert('Image files must be 10 MB or smaller.');
        this.value = '';
        preview.src = '';
        previewContainer.style.display = 'none';
        updateSubmitButton();
        return;
    }

    // Create the preview
    previewUrl = URL.createObjectURL(file);
    preview.src = previewUrl;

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

    if (files.length > 0 && files[0].type.startsWith('image/')) {
        imageInput.files = files;
        imageInput.dispatchEvent(new Event('change'));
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
    uploadStatusMessage.textContent = 'Uploading image...';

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

    } catch (error) {
        console.error('Image upload error:', error);

        uploadStatusMessage.className = 'alert alert-danger mb-0';
        uploadStatusMessage.textContent = error.message;

    } finally {
        updateSubmitButton();
    }
});